"""Map definitions and transfer results are kept separate from discovery in the source conditions."""
from paper4 import *
from geometry4 import maps as registry
from atlas import TRAIN_MAPS,HELD,EVAL_MAPS,BLOCKS

def pitch(z,left,top,width,accent):
    p=width/30
    def loc(x,y):return left+(x+15)*p,top+(12-y)*p
    a,b=loc(0,0)
    elements=[f'<rect x="{left}" y="{top}" width="{width}" height="{p*24}" fill="#f6f8f7" stroke="#b9cdca"/>',
        f'<path d="M{left} {b}H{left+width}M{a} {top}V{top+p*24}" stroke="#d9e4e2" stroke-width=".85"/>',
        f'<circle cx="{a}" cy="{b}" r="{p*4}" fill="#e0e8ef" stroke="#668298" stroke-dasharray="3,2"/>']
    for (x,y),c in zip(z['sites'],z['capacity']):
        a,b=loc(x,y)
        elements.append(f'<circle cx="{a}" cy="{b}" r="{1.85*p}" fill="{accent if c else "#e1e5e4"}" fill-opacity=".78" stroke="{accent if c else "#888f88"}"/>')
        elements.append(f'<circle cx="{a}" cy="{b}" r="{1.85*p*.19}" fill="white"/>')
    return elements

def layout():
    q=registry()
    z=q['maps']
    keys=[MAIN,*TRAIN_MAPS[-2:],HELD[0],*HELD[2:]]
    captions=['主图 · 原有坐标','内移 · 源图','后撤 · 源图','前突 · 两档承伤','纵深 · 只改坐标','错位 · 同时改资源']
    lines=[]
    for i,(k,title) in enumerate(zip(keys,captions)):
        x=16+i%3*225;y=194*(i//3)+5
        color='#06786d' if i<3 else '#aa541f'
        lines.extend([text_at(x+95,y+15,title,14,'middle',color,True),*pitch(z[k],x,y+29,190,color)])
    intro='原图、稀缺资源图与主图的防护点坐标相同。只调容量和承伤，测不到对新空间的适应。这里加入两种训练布局，另把三种新布局留到选型完成之后。'
    body=heading('六种空间布局，按真实坐标等比例绘制','上排为源图，下排为留出布局')
    body+=chart('六种主要布局的可用点位与中心控制区',388,lines)
    body+=small('场地横向 30、纵向 24。彩色圆为半径 1.85 的防护区，中心蓝灰虚线圆为半径 4 的控制区。各图均按中轴镜像。第一格代表三种源条件的点位，稀缺图仅两侧中点有余量。')
    body+=heading('四种留出条件只在冻结后使用','承伤越低，防护越强。容量为单点初始格数')
    body+=tab('条件|容量|承伤|左半场坐标（右半场镜像）',[[M4[k],n(z[k]['capacity'][0]),n(z[k]['damage'])+'%',
        '　'.join('('+digit(x)+', '+digit(y)+')' for x,y in z[k]['sites'][:3])] for k in HELD])
    body+=box('前突 90 和纵深对比主图，只移动防护点。前突 55 对比前突 90，只改承伤。错位同时变更坐标、容量与承伤。主分析先平均两幅前突，再按三种布局等权。')
    page(C,'layout','C0–C3   |   跨图问题的定义','先把位置变化与资源变化分开',intro,body,
         '第 101、104、111、112 节   /   atlas/maps 和 Arena/Assets/Lab/World.cs，坐标可在地图读本核对','slim')

def field_layout():
    q=registry();z=q['maps']
    lines=[]
    for i,k in enumerate(q['stress']):
        x=10+i%5*135;y=i//5*110+4
        color='#335e80' if not i else '#06786d'
        lines.extend([*pitch(z[k[0]],x,y+16,111,color),text_at(x+55.5,y+10,'基准' if i==0 else f'{i:02d}',11.7,'middle',color,True)])
    body=heading('一个基准与 24 种新布局','每格都测试 4 种资源组合')
    body+=chart('C5 所有几何布局，左上为原始坐标，其余按生成顺序编号',551,lines)
    body+=p('在左半场低、中、高三个带各抽一点，再左右镜像。排除与既有图重复、防护区相交或超出边界的候选。每种布局分别交叉 4 或 16 格、承伤 90% 或 55%，共 100 个配置。')
    body+=small('每个配置使用同一批 24 个开局与 8 个本地控制器，每个开局有 36 个成对条件。基准不并入新布局均值。全程不再拟合，不用这些结果挑选主实验的控制器。')
    body+=box('此处扩展的是固定场地内的对称防护点分布。中心控制区、视野、障碍设置、队伍规模和动作空间都没有变化。这一轮没有在新布局上运行语言模型。','warn')
    page(C,'geometries','C5   |   新布局压力复验','再换 24 种布局，尽量排除巧合',
       '三种留出布局仍可能碰巧适合某一条规则。另用预先固定的随机程序生成一批布局，让容量与防护强度在每一张图上都完整交叉。',body,
       '第 128、129 节   /   field_index 的 coords、draws 与 plan，生成种子 95901','slim')

def method():
    from geo_policy import OPTIONS,DIRECT
    require_equal(OPTIONS,('Strong','Margin','Extend','Forecast'),'declared four selectors')
    require_equal(DIRECT,('Multi','Resource','Spatial'),'feature sets')
    lead='用源图数据做两类调整。第一类把可见的资源和几何信息交给决策器。第二类只在特定条件下保留固守，其余时刻沿用原来的选择器。'
    body=heading('第一类，重新拟合五个姿态的价值','同一批有效源图分支，λ = 0.01')
    body+=tab('选择器|输入差别|变量数|二次展开后列数',[
        ['多图基础','纯状态的十个变换','10','66'],
        ['资源特征','再加减伤、余量、有效点数与双方受护人数','15','136'],
        ['空间特征','再加朝敌方向投影和防护点距圆心距离','17','171']],style='left2')
    body+=p('使用发出提议时的最近有效防护点。没有可用点时三者都回退到 S0。模型提示不加新文字。新增字段假定双方位置和防护资源公开，不读取对手身份、地图名或未来。')
    body+=small('变量与列数同时增加。这三组可以说明加入某一组信息和参数后的表现，不能单独识别每个字段或每个新增参数的贡献。')
    body+=heading('第二类，何时在发出提议前确定固守？','有可用防护点才会触发')
    body+=p('H 表示状态规则建议固守。M 是空间特征头的固守预测值减去另外四项的最大值，保留十位小数。下列扩展条件要求双方距离 ≤ 10，且 M ≥ 0.02。')
    body+=tab('条件|触发固守的条件|角色',[
        ['Hard','H','不参与选型的对照'],
        ['Strong','H 且减伤至少 20%','候选一'],
        ['Margin','H 且 M ≥ −0.02','候选二'],
        ['Extend','满足 Strong，或满足扩展条件且距防护点 < 3.6','候选三'],
        ['Forecast','满足 Margin，或满足扩展条件且距防护点 < 5','候选四']],style='left2')
    body+=box('源图统一从 S0 开始试四个条件，选定后分别移植到 S0 和 F0。触发时直接提议固守，模型组省去本次五问。所有提议仍须等待同样的延迟，并在收件时复核。')
    body+=p('举例说明。若规则未推荐固守，双方距离 8，M 为 0.03，防护点距我方 4，则仅 Forecast 触发。将距离 4 改为 3，Extend 也触发。')
    body+=small('从未触发时要核对投递及胜负。完全相同的策略即使各跑一次也不能充当两份独立的改进证据。')
    page(C,'methods-transfer','C1 / C2   |   两条适配路径','公开的地图信息怎样进入决策？',lead,body,
        '第 104、112 节　·　c_fit.py、geo_policy.py　·　选择前不读取目标图成绩','slim')
