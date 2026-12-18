// Loopback-only gRPC bridge. JSON encoding keeps one auditable request schema in Unity and Go.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
)

type codec struct{}

func (codec) Name() string                  { return "json" }
func (codec) Marshal(v any) ([]byte, error) { return json.Marshal(v) }
func (codec) Unmarshal(b []byte, v any) error {
	d := json.NewDecoder(bytes.NewReader(b))
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return err
	}
	if d.Decode(new(any)) != io.EOF {
		return errors.New("trailing input")
	}
	return nil
}

type Query struct {
	Episode string  `json:"episode"`
	Request int     `json:"request_id"`
	Tick    int     `json:"snapshot_tick"`
	Blue    int     `json:"blue_hp"`
	Red     int     `json:"red_hp"`
	Allies  int     `json:"blue_alive"`
	Rivals  int     `json:"red_alive"`
	Range   float64 `json:"distance"`
	Pad     float64 `json:"pad_distance"`
	Active  string  `json:"active"`
	History bool    `json:"history"`
	Net     int     `json:"hp_swing"`
	Closing float64 `json:"closing"`
}
type Reply struct {
	Episode string   `json:"episode"`
	Request int      `json:"request_id"`
	Tick    int      `json:"snapshot_tick"`
	Tag     string   `json:"tag"`
	Backend string   `json:"backend"`
	Input   int      `json:"prompt_tokens"`
	Output  int      `json:"completion_tokens"`
	MS      float64  `json:"inference_ms"`
	Raw     string   `json:"raw,omitempty"`
	Scores  []Scores `json:"scores,omitempty"`
	Probes  []Probe  `json:"probes,omitempty"`
}

var tags = []string{"Surround", "Push", "Flank", "Hold", "Retreat"}

func valid(s string) bool {
	for _, t := range tags {
		if s == t {
			return true
		}
	}
	return false
}

const instruction = "Select one posture for BLUE in an abstract 5 vs 5 arena game. Score is remaining HP difference plus center control. Push closes distance. Surround spreads out around red. Flank moves to the side. Hold protects on a live pad. Retreat increases separation. The central circle rewards presence. Pressure is possible within 10 game units. A negative HP swing means blue has been losing more points. A positive closing value means the teams are getting closer. Choose the posture best for the current game state."

var template = "v1"

const instructionV2 = "You direct blue in a five-unit arena game. Win on HP balance and center control. Select one immediate move based on the numbers, not a permanent style. Push closes a large gap to contest the center or exploits a clear advantage. Hold retains protection; it is useful on a live nearby pad with a rival in range, but wasteful far from the action or far from a pad. Retreat trades ground for separation if heavily outmatched at short distance. Surround spreads out against a close cluster. Flank changes the angle to avoid a direct contest. Engagement distance is 10. HP swing below zero is bad. Positive closing means the gap shrank. Which single move best fits now?"

func prompt(q Query) string {
	s := fmt.Sprintf("Blue HP %d (%d active), red HP %d (%d active). Distance %.1f. Nearest active pad %.1f (-1 means none). Currently %s.", q.Blue, q.Allies, q.Red, q.Rivals, q.Range, q.Pad, q.Active)
	if q.History {
		s += fmt.Sprintf(" Latest visible window up to 2s: HP swing %+d, closing %+.1f.", q.Net, q.Closing)
	}
	return s
}

// Fixed, authored demonstrations. Only observable variables are shown to the model.
const few = "In this game Blue wants to retain HP and occupy the middle. Read the state and classify the next Blue posture. Push closes distance. Hold stays on a nearby pad in reach of the other team. Retreat disengages. Flank changes angle. Surround spreads around a close group. Input columns: Blue HP, red HP, blue count, red count, distance, nearest live pad distance (-1 means absent). Optional observations: recent change in Blue HP advantage, decrease in team distance. Answer with one label."

var examples = [][2]string{
	{"500,500,5,5,18,4", "Push"},
	{"94,285,2,4,3,6", "Retreat"},
	{"355,338,5,5,7,0", "Hold"},
	{"260,267,4,4,9,6", "Flank"},
	{"210,180,4,3,2,5", "Surround"},
}

func fewShot(q Query) []byte {
	messages := []map[string]string{{"role": "system", "content": few}}
	for _, x := range examples {
		messages = append(messages, map[string]string{"role": "user", "content": x[0]}, map[string]string{"role": "assistant", "content": x[1]})
	}
	obs := fmt.Sprintf("%d,%d,%d,%d,%.0f,%.0f", q.Blue, q.Red, q.Allies, q.Rivals, q.Range, q.Pad)
	if q.History {
		obs += fmt.Sprintf("; trend %+d,%+.0f", q.Net, q.Closing)
	}
	messages = append(messages, map[string]string{"role": "user", "content": obs})
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8,
		"messages": messages, "structured_outputs": map[string]any{"choice": tags}})
	return b
}
func body(q Query) []byte {
	if studyCodes(template) != nil {
		return studyBody(q, template)
	}
	if template == "v6c" || template == "v6d" || template == "v6e" {
		system, user := screenText(q, template)
		b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8,
			"messages":           []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}},
			"structured_outputs": map[string]any{"choice": tags}})
		return b
	}
	if template == "v5" {
		return exampleCards(q)
	}
	if template == "v4" {
		return annotated(q)
	}
	if template == "v3" {
		return fewShot(q)
	}
	system := instruction
	if template == "v2" {
		system = instructionV2
	}
	b, _ := json.Marshal(map[string]any{"model": "lab-qwen", "temperature": 0, "seed": 17, "max_tokens": 8,
		"messages":           []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": prompt(q)}},
		"structured_outputs": map[string]any{"choice": tags}})
	return b
}

type bridge struct {
	mu     sync.Mutex
	busy   map[string]bool
	mock   bool
	url    string
	client *http.Client
	log    *json.Encoder
}
type selector interface {
	Select(context.Context, *Query) (*Reply, error)
}

func (s *bridge) Select(ctx context.Context, q *Query) (*Reply, error) {
	if q.Episode == "" || len(q.Episode) > 96 || q.Request < 1 || q.Tick < 0 || q.Tick >= 450 || q.Blue < 1 || q.Blue > 500 || q.Red < 1 || q.Red > 500 || q.Allies < 1 || q.Allies > 5 || q.Rivals < 1 || q.Rivals > 5 || q.Range < 0 || q.Range > 40 || !valid(q.Active) {
		return nil, status.Error(codes.InvalidArgument, "bad observation")
	}
	s.mu.Lock()
	if s.busy[q.Episode] {
		s.mu.Unlock()
		return nil, status.Error(codes.ResourceExhausted, "request in flight")
	}
	s.busy[q.Episode] = true
	s.mu.Unlock()
	defer func() { s.mu.Lock(); delete(s.busy, q.Episode); s.mu.Unlock() }()
	r := &Reply{Episode: q.Episode, Request: q.Request, Tick: q.Tick, Backend: "vllm"}
	started := time.Now()
	b := body(*q)
	var failure string
	defer func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.log != nil {
			s.log.Encode(map[string]any{"query": q, "wire": json.RawMessage(b), "reply": r, "error": failure})
		}
	}()
	if s.mock {
		r.Backend = "fixture"
		r.Tag = tags[(q.Request-1)%len(tags)]
	} else if probeVariant(template) {
		var err error
		b, err = s.probe(ctx, *q, template, r)
		if err != nil {
			failure = err.Error()
			r.MS = float64(time.Since(started).Microseconds()) / 1000
			return nil, status.Error(codes.Unavailable, failure)
		}
	} else if err := s.chat(ctx, b, r); err != nil {
		failure = err.Error()
		r.MS = float64(time.Since(started).Microseconds()) / 1000
		return nil, status.Error(codes.Unavailable, failure)
	}
	r.MS = float64(time.Since(started).Microseconds()) / 1000
	return r, nil
}
func (s *bridge) chat(ctx context.Context, b []byte, r *Reply) error {
	req, err := http.NewRequestWithContext(ctx, "POST", s.url, bytes.NewReader(b))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := s.client.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if err != nil {
		return err
	}
	if res.StatusCode != 200 {
		return fmt.Errorf("vLLM status %d %.400s", res.StatusCode, raw)
	}
	var x struct {
		Choices []struct {
			Message struct{ Content string }
			Probs   struct {
				Content []struct {
					Top []Scores `json:"top_logprobs"`
				} `json:"content"`
			} `json:"logprobs"`
			Finish string `json:"finish_reason"`
		}
		Usage struct {
			Input  int `json:"prompt_tokens"`
			Output int `json:"completion_tokens"`
		}
	}
	if err = json.Unmarshal(raw, &x); err != nil {
		return err
	}
	r.Input = x.Usage.Input
	r.Output = x.Usage.Output
	if len(x.Choices) != 1 || x.Choices[0].Finish != "stop" || r.Input == 0 || r.Output == 0 {
		return fmt.Errorf("incomplete reply: %.300s", raw)
	}
	r.Tag = strings.TrimSpace(x.Choices[0].Message.Content)
	if choices := studyCodes(template); choices != nil {
		r.Raw = r.Tag
		if len(x.Choices[0].Probs.Content) == 0 {
			return errors.New("no first token scores")
		}
		r.Scores = x.Choices[0].Probs.Content[0].Top
		r.Tag = ""
		for i, label := range choices {
			if label == r.Raw {
				r.Tag = tags[i]
				break
			}
		}
	}
	if !valid(r.Tag) {
		return errors.New("invalid posture")
	}
	return nil
}

func handler(srv any, ctx context.Context, dec func(any) error, interceptor grpc.UnaryServerInterceptor) (any, error) {
	q := new(Query)
	if err := dec(q); err != nil {
		return nil, err
	}
	service := srv.(selector)
	if interceptor == nil {
		return service.Select(ctx, q)
	}
	return interceptor(ctx, q, &grpc.UnaryServerInfo{Server: srv, FullMethod: "/lab.Selector/Select"}, func(c context.Context, v any) (any, error) { return service.Select(c, v.(*Query)) })
}
func main() {
	port := flag.Int("port", 18472, "loopback grpc port")
	httpPort := flag.Int("llm", 18471, "loopback vLLM port")
	mock := flag.Bool("fixture", false, "mark all outputs as a deterministic transport fixture")
	path := flag.String("audit", "", "new JSONL audit file")
	flag.StringVar(&template, "prompt", "v1", "v1 through v5, v6c/d/e, v7h/a/n/e with optional -reverse")
	flag.Parse()
	if template != "v1" && template != "v2" && template != "v3" && template != "v4" && template != "v5" && template != "v6c" && template != "v6d" && template != "v6e" && studyCodes(template) == nil && !probeVariant(template) {
		log.Fatal("unknown prompt")
	}
	f, err := os.OpenFile(*path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		log.Fatal(err)
	}
	defer f.Close()
	br := &bridge{busy: map[string]bool{}, mock: *mock, url: fmt.Sprintf("http://127.0.0.1:%d/v1/chat/completions", *httpPort), client: &http.Client{Timeout: 60 * time.Second}, log: json.NewEncoder(f)}
	sock, err := net.Listen("tcp", fmt.Sprintf("127.0.0.1:%d", *port))
	if err != nil {
		log.Fatal(err)
	}
	s := grpc.NewServer(grpc.ForceServerCodec(codec{}), grpc.MaxRecvMsgSize(8192))
	s.RegisterService(&grpc.ServiceDesc{ServiceName: "lab.Selector", HandlerType: (*selector)(nil), Methods: []grpc.MethodDesc{{MethodName: "Select", Handler: handler}}}, br)
	log.Println("listening", sock.Addr(), "fixture", *mock)
	if err := s.Serve(sock); err != nil {
		log.Fatal(err)
	}
}
