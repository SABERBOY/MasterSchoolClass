package main

import "fmt"

// Only C7 builds include this file. The selected route and the five action
// questions are unchanged. The extension uses the same integers as atlasInfo.
func spatialText(q Query, v string) string {
    if v!="v9e" || q.Episode=="hardware" || atlas.Kind=="" || q.GuardPercent==nil { return "" }
    resource:=fmt.Sprintf(" Cover reduces damage by %d%%. Active pads: %d. Nearest pad charges: %d. Sheltered players: Blue %d, Red %d.",
        *q.GuardPercent,*q.LiveCount,*q.NearestCharge,*q.BlueShelter,*q.RedShelter)
    if *q.LiveCount==0 {return resource+" No active pad location."}
    return resource+fmt.Sprintf(" Nearest pad projection toward Red from Blue: %+.1f. Distance from that pad to arena center: %.1f.",
        float64(*q.Toward)/10,float64(*q.Radial)/10)
}
