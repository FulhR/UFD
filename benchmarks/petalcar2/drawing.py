"""Writes the two-seat electric car as a 3D Builds project. mm; x right, y backwards (0 = 2.4 m behind the nose), z up from the road."""
import json,os,shutil,sys
REST=(314.1,-150,400)
XF,XR,YT,R,HF,HR=-1550,1250,730,300,97.5,122.5
def part(name,title,mat,col,made,body,extra=''):
    return f'{name}.part',f'partdown 3\npart "{title}" {{\n  material {mat}\n  color "{col}"\n  {made}\n{extra}{body}\n}}\n'
BASE='  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])'
AX='  frame base = place(origin: [0, 0, 0], z: [1, 0, 0], x: [0, 1, 0])'
def box(n,x0,y0,z0,x1,y1,z1,corner=0,op='extrude',on='xy'):
    c=f', corner: {corner} mm' if corner else ''
    return f'  sketch {n}_s on xy({z0} mm) {{ o = rect({x1-x0} mm, {y1-y0} mm, center: [{(x0+x1)/2} mm, {(y0+y1)/2} mm]{c}) }}\n  {n} = extrude({n}_s, {z1-z0} mm)\n'
def rev(n,pts,op='revolve'):
    p=', '.join(f'[{a} mm, {b} mm]' for a,b in pts)      # (x along the axle, radius)
    return f'  sketch {n}_s on xy {{ o = polygon([{p}]) }}\n  {n} = '+(f'revolve({n}_s, axis: x)\n' if op=='revolve' else f'cut({n}_s, axis: x)\n')
def tube(n,pts,d,bend=None,wall=None):
    p=', '.join(f'[{a} mm, {b} mm, {c} mm]' for a,b,c in pts)
    return f'  {n} = tube(along: [{p}], d: {d} mm'+(f', bend: {bend} mm' if bend else '')+(f', wall: {wall} mm' if wall else '')+')\n'
def files(skins):
    F=[]
    # wheels -----------------------------------------------------------------------------------------------
    for n,h,rim in(('front',HF,216),('rear',HR,216)):
        t=rev('tread',[(-h+6,rim-4),(-h,rim+14),(-h,R-26),(-h+16,R),(h-16,R),(h,R-26),(h,rim+14),(h-6,rim-4)])
        t+=''.join(rev(f'groove_{i}',[(c-4,R+2),(c-4,R-7),(c+4,R-7),(c+4,R+2)],'cut') for i,c in enumerate((-.45*h,0,.45*h)))
        F.append(part(f'tyre_{n}',f'Road tyre, {n}','"Rubber" (density: 340 kg/m3)','#3a3d42','bought',t+AX))
        w=rev('barrel',[(-h+4,rim-4),(-h+4,rim-14),(h-26,rim-20),(h-26,58),(h-12,58),(h-12,rim-16),(h-4,rim-14),(h-4,rim-4)])+rev('hub',[(h-60,30),(h-60,70),(h-12,70),(h-12,30)])
        w+=f'''  // five petals, the motif of the motor, leave light windows between them
  sketch window_s on yz({h-5} mm) {{ one = circle(d: 92 mm, center: [140 mm, 0]) + polygon([[92 mm, -18 mm], [92 mm, 18 mm], [150 mm, 44 mm], [150 mm, -44 mm]])
    o = spin(one, count: 5) }}
  windows = cut(window_s, depth: 26 mm)
'''
        F.append(part(f'rim_{n}',f'Wheel, {n}','"Magnesium AZ91" (density: 1810 kg/m3)','#777d85','made by forge then machine',w+AX))
    F.append(part('disc','Brake disc','"Carbon ceramic" (density: 2400 kg/m3)','#6d6f73','made by mold then machine',rev('ring',[(-14,95),(-14,175),(14,175),(14,95)])+rev('bell',[(-14,40),(-14,100),(-8,100),(-8,40)])+'''  sketch vents_s on yz(20 mm) { one = circle(d: 7 mm, center: [125 mm, 0]) + circle(d: 7 mm, center: [147 mm, 28 mm])
    o = spin(one, count: 18) }
  vents = cut(vents_s, depth: 50 mm)
'''+AX))
    F.append(part('caliper','Brake caliper','"7075-T6"','#ff5a14','made by machine','''  sketch s on yz(-32 mm) { o = path([-150 mm, 60 mm], arc([-150 mm, -60 mm], through: [-196 mm, 0]), line([-104 mm, -42 mm]), arc([-104 mm, 42 mm], through: [-113 mm, 0])) }
  body = extrude(s, 64 mm)
  sketch slot_s on yz(-16 mm) { o = circle(r: 178 mm) }
  slot = cut(slot_s, depth: -32 mm)
'''.replace('  sketch slot_s on yz(-16 mm) { o = circle(r: 178 mm) }\n  slot = cut(slot_s, depth: -32 mm)\n','  sketch slot_s on yz(16 mm) { o = circle(r: 178 mm) }\n  slot = cut(slot_s, depth: 32 mm)\n')+AX))
    # why: both arms run inside the bridge, so that no rod stands in the air. 56 mm between them loads the joints a lot
    for n,y,h,inner in(('front',XF,HF,250),('rear',XR,HR,235)):
        xi=YT-h+30; z=R-8
        b0=box('upright',xi-20,y-46,z-70,xi+12,y+46,z+70,8)
        e=xi-8 if n=='rear' else xi-26
        b=b0 if n=='rear' else ''
        # why: the lower arm carries the wheel through its bending, so it is two boxes, one on each side of the drive shaft
        for k,sg in(('a',-1),('b',1)):
            b+=box(f'arm_{k}',inner,y+sg*70-25,z-38,e,y+sg*70+25,z+2,5)+tube(f'link_{k}',[(e,y+sg*36,z+28),(inner,y+sg*78,z+28)],20)
        b+=box('arm_foot',e-24,y-95,z-38,e,y+95,z-16,4)+''.join(tube(f'pivot_{k}',[(inner,y+sg*52,z+26),(inner,y+sg*86,z+26)],22)+tube(f'pivot_low_{k}',[(inner,y+sg*36,z-18),(inner,y+sg*96,z-18)],30) for k,sg in(('a',-1),('b',1)))
        if n=='rear':
            b+=f'  sketch shaft_s on yz({xi+20} mm) {{ o = circle(d: 62 mm, center: [{y} mm, {z} mm]) }}\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
        else: b+=f'  sketch shaft_s on yz({e+10} mm) {{ o = circle(d: 62 mm, center: [{y} mm, {z} mm]) }}\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
        F.append(part(f'corner_{n}',f'Arms and upright, {n}','"Ti-6Al-4V"','#8d9499','made by forge then machine then weld',b+BASE))
        s0=-1 if n=='front' else 1
        b=tube('rod',[(0,0,0),(0,250,0)],14)+tube('body',[(0,0,0),(0,130,0)],40)+tube('spring',[(0,60,0),(0,200,0)],56,wall=8)
        if n=='front': F.append(part('damper','Spring and damper, lying in the cabin wall','"300M steel" (density: 3500 kg/m3)','#d9a441','bought',b+BASE))
    for n,x0,x1 in(('front',150,YT-HF+34),('rear',112,YT-HR+40)):
        F.append(part(f'shaft_{n}',f'Drive shaft, {n}','"300M steel" (density: 7830 kg/m3)','#aab2b8','made by turn',rev('bar',[(x0+45,0),(x0+45,15),(x1-45,15),(x1-45,0)])+rev('joint_in',[(x0,0),(x0,30),(x0+58,28),(x0+70,15),(x0+70,0)])+rev('joint_out',[(x1,0),(x1,24),(x1-40,28),(x1-66,15),(x1-66,0)])+AX))
    b=box('body',-44,-30,-66,-26,30,66,6)+tube('steering_arm',[(-35,10,60),(-43,129,116)],18)+tube('ball_up',[(-62,0,28),(-40,0,28)],16)+tube('ball_low',[(-62,0,-18),(-40,0,-18)],22)
    b+='  sketch shaft_s on yz(-10 mm) { o = circle(d: 58 mm) }\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
    F.append(part('upright_front','Front upright, turns with the wheel','"Ti-6Al-4V"','#8d9499','made by forge then machine',b+BASE))
    F.append(part('rack','Steering rack with its tie rods','"300M steel" (density: 7830 kg/m3)','#aab2b8','made by turn',tube('bar',[(-183,82,0),(183,82,0)],22,wall=5)+tube('tie_r',[(183,82,0),(645,128,0)],16,wall=3)+tube('tie_l',[(-183,82,0),(-645,128,0)],16,wall=3)+BASE+'\n  frame slide = place(origin: [0, 0, 0], z: [1, 0, 0], x: [0, 1, 0])\n'))
    F.append(part('rack_case','Housing of the steering rack','"6061-T6"','#596069','made by machine',tube('case',[(-120,82,0),(120,82,0)],44,wall=10)+tube('motor_s',[(-60,82,40),(60,82,40)],50)+BASE))
    F.append(part('front_cover','Cover of the front wheel, turns with it','"Carbon fibre and foam" (density: 420 kg/m3)','#c4161c','made by layup','  shape = import("front_cover.stl")\n'+BASE))
    F.append(part('tie_fairing','Fairing of the tie rods','"Carbon fibre and foam" (density: 420 kg/m3)','#24272b','made by layup','  shape = import("tie_fairing.stl")\n'+BASE))
    F.append(part('boot','Stretch sleeve between the bridge and the front cover','"Rubber" (density: 340 kg/m3)','#1c1f22','bought','  shape = import("boot.stl")\n'+BASE))
    F.append(part('web','Stretch sheet of the front cover','"Rubber" (density: 340 kg/m3)','#1c1f22','bought','  shape = import("web.stl")\n'+BASE))
    # wing
    F.append(part('wing','Half of the rear wing','"Carbon fibre and foam" (density: 420 kg/m3)','#24272b','made by layup','  shape = import("wing.stl")\n  frame hinge = place(origin: [0, 0, 0], z: [1, 0, 0], x: [0, 1, 0])\n'))
    # battery ------------------------------------------------------------------------------------------------
    b=box('tray',-76,-975,62,76,975,72,14)+box('spine',-4,-965,70,4,965,316)
    F.append(part('battery_case','Battery tray and cold plate, one side','"6061-T6"','#b9c0c4','made by machine then weld',b+BASE))
    b=''.join(box(f'module_{i}',-88,-960+i*193.5,74,-6,-960+i*193.5+186,312,8) for i in range(10))+''.join(box(f'module_out_{i}',6,-960+i*193.5,74,88,-960+i*193.5+186,312,8) for i in range(10))
    F.append(part('battery','Battery, 2050 round cells in 20 blocks, one side','"Lithium cells and frame" (density: 2100 kg/m3)','#3f7f74','made by weld as "Laser welding"',b+BASE))
    F.append(part('side_foam','Side crush foam','"Aluminium foam" (density: 250 kg/m3)','#d8cfa8','made by cast',box('foam',0,-660,134,20,900,270,6)+BASE))
    # cell of the people
    b=box('floor',-98,-900,168,98,935,182,30)
    for n,y,q in(('hoop_a',160,((164,190),(202,228),(258,330),(322,560),(180,1050))),('hoop_b',915,((182,222),(208,252),(236,340),(286,560),(138,1002)))):
        b+=tube(n,[(-x,y,z) for x,z in q]+[(x,y,z) for x,z in q[::-1]],30,bend=22)
        b+=tube(n+'_foot_l',[(-q[0][0],y,q[0][1]),(-80,y,182)],28)+tube(n+'_foot_r',[(q[0][0],y,q[0][1]),(80,y,182)],28)
    b+=tube('rail_r',[(222,-1250,455),(318,-450,540),(318,400,540),(270,930,540)],26,bend=300)+tube('rail_l',[(-222,-1250,455),(-318,-450,540),(-318,400,540),(-270,930,540)],26,bend=300)
    F.append(part('cell','Safety cell: floor, hoops and rails','"Carbon fibre and foam" (density: 700 kg/m3)','#55606a','made by layup',b+BASE))
    # crash boxes
    b=''.join(box(f'cone_{i}',-150+20*i,-1840-90*i,225+10*i,150-20*i,-1840-90*i+88,415-26*i,18) for i in range(5))
    F.append(part('crash_front','Front crash structure','"Carbon fibre" (density: 500 kg/m3)','#d9a441','made by layup',b+BASE))
    b=''.join(box(f'cone_{i}',-80+9*i,1560+105*i,310+6*i,80-9*i,1560+105*i+102,600-26*i,16) for i in range(6))
    F.append(part('crash_rear','Rear crash structure','"Carbon fibre" (density: 500 kg/m3)','#d9a441','made by layup',b+BASE))
    # seats: back edge given by where the base of the back stands
    s='''  // why: the back leans 42 degrees, so that a person 1.90 m tall stays under the roof
  sketch side_s on yz(-155 mm) { o = path([0, 181 mm], line([-470 mm, 212 mm]), line([-475 mm, 232 mm]), line([-30 mm, 200 mm]), line([472 mm, 757 mm]), line([515 mm, 905 mm]), line([541 mm, 897 mm]), line([513 mm, 740 mm])) }
  shell_ = extrude(side_s, 310 mm)
  sketch head_s on yz(-250 mm) { o = polygon([[340 mm, 850 mm], [460 mm, 1010 mm], [460 mm, 850 mm]]) }
  sketch trim_s on yz(250 mm) { o = polygon([[300 mm, 832 mm], [470 mm, 760 mm], [500 mm, 1000 mm], [385 mm, 1000 mm]]) - polygon([[0, 0], [1 mm, 0], [0, 1 mm]]) }
'''.replace('shell_','shell_body')
    s=s.split('  sketch head_s')[0]
    s+='''  soft = fillet(edges(shell_body.start + shell_body.end), 6 mm)
'''
    F.append(part('seat','Seat','"Carbon fibre and foam" (density: 300 kg/m3)','#3b3f45','made by layup then sew',s+BASE))
    b='''  sketch yoke_s on xz { o = round(rect(300 mm, 150 mm, corner: 45 mm) - rect(236 mm, 92 mm, center: [0, 8 mm], corner: 24 mm), 4 mm) }
  yoke = extrude(yoke_s, 26 mm)
  sketch boss_s on xz { o = rect(110 mm, 60 mm, center: [0, -40 mm], corner: 12 mm) }
  boss = extrude(boss_s, 40 mm)
  column = tube(along: [[0, -30 mm, -40 mm], [0, -420 mm, -110 mm]], d: 30 mm)
'''
    F.append(part('yoke','Steering yoke','"Magnesium AZ91" (density: 1810 kg/m3)','#6b7480','made by cast then machine',b+BASE))
    b=box('panel',-170,-1080,585,170,-1068,665,5)
    F.append(part('screen','Screen','"Glass" (density: 2400 kg/m3)','#1f4f66','bought',b+BASE))
    # shield between the rear motor and the passenger
    F.append(part('burst_shield','Shield ahead of the rear motor','"Aramid and epoxy" (density: 1400 kg/m3)','#c9b458','made by layup','''  // why: the rotors spin in the plane of the passenger's back; this wall is meant to catch pieces that fly forwards
  sketch s on yz(-112 mm) { o = path([1114.5 mm, 186.1 mm], arc([1185.6 mm, 451.5 mm], through: [1083.9 mm, 336.5 mm]), line([1177.3 mm, 471.9 mm]), arc([1097.1 mm, 172.6 mm], through: [1062.6 mm, 342.2 mm])) }
  wall = extrude(s, 224 mm)
'''+BASE))
    # power electronics, cooling, front motors
    b=box('case',-122,825,205,122,1045,277,16)+''.join(box(f'fin_{i}',-112+i*24,840,277,-104+i*24,1030,287) for i in range(10))
    F.append(part('inverter','Inverters of the rear motor','"6061-T6"','#d9593d','made by machine',b+BASE))
    b=''.join(rev(f'can_{i}',[(s*18,20),(s*18,104),(s*30,114),(s*62,114),(s*74,104),(s*74,60),(s*148,46),(s*148,20)] if s>0 else [(s*18,20),(s*148,20),(s*148,46),(s*74,60),(s*74,104),(s*62,114),(s*30,114),(s*18,104)]) for i,s in enumerate((-1,1)))+rev('wall',[(-20,20),(-20,110),(20,110),(20,20)])
    F.append(part('front_motors','Pair of small petal motors, front','"7075-T6" (density: 2810 kg/m3)','#9fb0bd','made by machine',b+AX))
    b=rev('body',[(110,30),(110,72),(126,80),(144,80),(150,60),(150,30)])
    F.append(part('radiator','Radiator','"6061-T6"','#8fa3ad','made by braze',box('core',-105,-26,-60,105,0,60,6)+''.join(box(f'tank_{i}',a,-30,-66,a+14,4,66,4) for i,a in enumerate((-112,98)))+BASE))
    # flaps
    F.append(part('flap','Flap between cabin and hull','"Carbon fibre" (density: 900 kg/m3)','#24272b','made by layup','''  param span = 400 mm in 150..500 mm "Span"
  param chord = 300 mm in 150..350 mm "Chord"
  sketch s on yz { o = path([0, 0], arc([chord, 6 mm], through: [chord * 0.45, 20 mm]), arc([0, -14 mm], through: [chord * 0.45, 0]), arc([0, 0], through: [-7 mm, -7 mm])) }
  blade = extrude(s, span)
  frame hinge = place(origin: [0, 0, -7 mm], z: [1, 0, 0], x: [0, 1, 0])
'''))
    # skins
    for n,t,m,c,mk in(('skin_upper','Painted body','"Carbon fibre and foam" (density: 90 kg/m3)','#c4161c','made by layup'),('skin_lower','Splitter, blades, fins and diffuser','"Carbon fibre and foam" (density: 90 kg/m3)','#24272b','made by layup'),('light_front','Front lights','"Polycarbonate" (density: 1200 kg/m3)','#f4fbff','bought'),('light_tail','Rear lights','"Polycarbonate" (density: 1200 kg/m3)','#e2382b','bought')):
        rest='' if n!='skin_upper' else f'  // rough: the calculated weight of the whole empty car less that of the parts drawn here, so that the scenes move the right weight\n  mass {REST[0]} kg\n  com [0, {REST[1]} mm, {REST[2]} mm]\n'
        F.append(part(n,t,m,c,mk,f'  shape = import("{n}.stl")\n'+BASE,rest))
    F.append(part('skin_glass','Canopy','"Polycarbonate" (density: 500 kg/m3)','#5d6b78','made by thermoform','  shape = import("skin_glass.stl")\n  frame hinge = place(origin: [-300 mm, 0, 700 mm], z: [0, 1, 0], x: [1, 0, 0])'))
    return F
def main_asm():
    a=['partdown 3','assembly "Two-seat electric car, 1200 hp, second body" {','  // x right, y backwards, z up from the road; the nose is at y = -2350 mm']
    A=a.append
    A('  use skin_upper = part("skin_upper.part")'); fx=[]
    def fr(n,x,y,z,ax='z',flip=False):
        v={'z':'z: [0, 0, 1]','x':'z: [1, 0, 0], x: [0, 1, 0]','-x':'z: [-1, 0, 0], x: [0, 1, 0]'}[ax]; A(f'  frame {n} = place(origin: [{x} mm, {y} mm, {z} mm], {v})')
    fr('zero',0,0,0)
    A('  joint j_skin = fixed(world, skin_upper.base, same_way: true)')
    for n in('skin_lower','light_front','light_tail','cell','crash_front','crash_rear','screen','inverter','burst_shield'):
        A(f'  use {n} = part("{n}.part")'); A(f'  joint j_{n} = fixed(skin_upper.base, {n}.base, same_way: true)')
    A('  use canopy = part("skin_glass.part")'); fr('canopy_axis',-300,0,700); a[-1]='  frame canopy_axis = place(origin: [-300 mm, 0, 700 mm], z: [0, 1, 0], x: [1, 0, 0])'
    A('  joint canopy_open = revolute(canopy_axis, canopy.hinge, same_way: true, limit: -75..0 deg)')
    for e,y,h in(('front',XF,HF),('rear',XR,HR)):
        for s,x in(('left',-YT),('right',YT)):
            k=f'{e}_{s}'; m=', mirror: yz' if s=='left' else ''
            fr(f'axle_{k}',x,y,R-8,'x'); fr(f'centre_{k}',0,y,R-8,'x')
            if e=='front':
                kp=700 if x>0 else -700; fr(f'kingpin_{s}',kp,y,R-8); A(f'  use upright_{s} = part("upright_front.part"{m})')
                a.append(f'  joint steer_{s} = revolute(kingpin_{s}, upright_{s}.base, same_way: true, limit: -42..42 deg)')
                A(f'  use tyre_{k} = part("tyre_{e}.part"{m})'); hub=f'place(origin: [{x-kp} mm, 0, 0], z: [1, 0, 0], x: [0, 1, 0])'
                A(f'  use cover_{s} = part("front_cover.part"{m})'); A(f'  joint j_cover_{s} = fixed(upright_{s}.base, cover_{s}.base, same_way: true, offset_a: place(origin: [0, 0, {-(R-8)} mm], z: [0, 0, 1], x: [1, 0, 0]))')
                A(f'  use web_{s} = part("web.part"{m})'); A(f'  joint j_web_{s} = fixed(cover_{s}.base, web_{s}.base, same_way: true)')
                A(f'  joint wheel_{k} = revolute(upright_{s}.base, tyre_{k}.base, same_way: true, offset_a: {hub})')
            else: A(f'  use tyre_{k} = part("tyre_{e}.part"{m})'); A(f'  joint wheel_{k} = revolute(axle_{k}, tyre_{k}.base, same_way: true)')
            A(f'  use rim_{k} = part("rim_{e}.part"{m})'); o=(lambda d:f'place(origin: [0, 0, {d} mm], z: [0, 0, -1], x: [1, 0, 0])') if m else (lambda d:f'place(origin: [0, 0, {d} mm], z: [0, 0, 1])')
            A(f'  joint j_rim_{k} = fixed(tyre_{k}.base, rim_{k}.base, same_way: true, offset_a: {o(0)})')
            A(f'  use disc_{k} = part("disc.part"{m})'); d=-(h-58) if s=='right' else h-58
            A(f'  frame disc_place_{k} = place(origin: [0, 0, 0], z: [0, 0, 1])'); 
            A(f'  joint j_disc_{k} = fixed(tyre_{k}.base, disc_{k}.base, same_way: true, offset_a: {o(d)})')
            A(f'  use shaft_{k} = part("shaft_{e}.part"{m})')
            if e=='rear': A(f'  joint j_shaft_{k} = fixed(tyre_{k}.base, shaft_{k}.base, same_way: true, offset_a: {o(-x)})')
            else: fr(f'shaft_place_{k}',0,y,R-8,'-x' if m else 'x'); A(f'  joint j_shaft_{k} = fixed(shaft_place_{k}, shaft_{k}.base, same_way: true)')
            cx=x+(-(h-58) if s=='right' else h-58)
            A(f'  use caliper_{k} = part("caliper.part"{m})')
            if e=='rear': fr(f'caliper_place_{k}',cx,y,R-8,'-x' if m else 'x'); A(f'  joint j_caliper_{k} = fixed(caliper_place_{k}, caliper_{k}.base, same_way: true)')
            else: A(f'  joint j_caliper_{k} = fixed(upright_{s}.base, caliper_{k}.base, same_way: true, offset_a: place(origin: [{cx-kp} mm, 0, 0], z: [{-1 if m else 1}, 0, 0], x: [0, 1, 0]))')
            fr(f'corner_place_{k}',0,0,0)
            A(f'  use corner_{k} = part("corner_{e}.part"{m})'); A(f'  joint j_corner_{k} = fixed(corner_place_{k}, corner_{k}.base, same_way: true)')
    fr('rack_place',0,XF,408); a[-1]=f'  frame rack_place = place(origin: [0, {XF} mm, 408 mm], z: [1, 0, 0], x: [0, 1, 0])'
    A('  use rack_case = part("rack_case.part")'); fr('rack_body',0,XF,408); A('  joint j_rack_case = fixed(rack_body, rack_case.base, same_way: true)')
    A('  use rack = part("rack.part")'); A('  joint rack_slide = prismatic(rack_place, rack.slide, same_way: true, follows: steer_right, ratio: -2.05 mm/deg)')
    A('  use boot = part("boot.part")'); A('  joint j_boot = fixed(skin_upper.base, boot.base, same_way: true)')
    A('  use tie_fairing = part("tie_fairing.part")'); A('  joint j_tie_fairing = fixed(rack.base, tie_fairing.base, same_way: true)')
    for s,m,z in(('right','','1'),('left',', mirror: yz','-1')):
        A(f'  use wing_{s} = part("wing.part"{m})'); a.append(f'  frame wing_axis_{s} = place(origin: [0, 2200 mm, 1030 mm], z: [{z}, 0, 0], x: [0, 1, 0])'); A(f'  joint wing_{s}_turn = revolute(wing_axis_{s}, wing_{s}.hinge, same_way: true, limit: '+('0..65 deg)' if s=='right' else '-65..0 deg)'))
    for k,x,y in(('front_left',-205,-1420),('front_right',205,-1420),('rear_left',-215,820),('rear_right',215,820)):
        fr(f'damper_place_{k}',x*.86,y,400 if 'rear' in k else 385); A(f'  use damper_{k} = part("damper.part")'); A(f'  joint j_damper_{k} = fixed(damper_place_{k}, damper_{k}.base, same_way: true)')
    for s,x in(('left',-YT),('right',YT)):
        fr(f'pack_{s}',x-(8 if x>0 else -8),-150,30); m=', mirror: yz' if s=='left' else ''
        for p in('battery_case','battery'): A(f'  use {p}_{s} = part("{p}.part"{m})'); A(f'  joint j_{p}_{s} = fixed(pack_{s}, {p}_{s}.base, same_way: true)')
        fr(f'foam_place_{s}',(x+88 if x>0 else x-88),-150,30); A(f'  use foam_{s} = part("side_foam.part"{m})'); A(f'  joint j_foam_{s} = fixed(foam_place_{s}, foam_{s}.base, same_way: true)')
    for s,y in(('driver',-420),('passenger',380)):
        fr(f'seat_place_{s}',0,y,0); A(f'  use seat_{s} = part("seat.part")'); A(f'  joint j_seat_{s} = fixed(seat_place_{s}, seat_{s}.base, same_way: true)')
    fr('yoke_place',0,-730,640); A('  use yoke = part("yoke.part")'); A('  joint j_yoke = fixed(yoke_place, yoke.base, same_way: true)')
    fr('front_drive',0,XF,R-1,'x'); A('  use front_motors = part("front_motors.part")'); A('  joint j_front = fixed(front_drive, front_motors.base, same_way: true)')
    fr('rear_drive',0,XR,R-8,'x'); A('  use motor = assembly("motor.asm")'); A('  joint j_motor = fixed(rear_drive, motor.wall.base, same_way: true)')
    for s,x in(('left',-1),('right',1)):
        fr(f'radiator_place_{s}',0,0,0)
    a[:]=[q for q in a if 'radiator_place' not in q]
    fr('radiator_place',0,-1716,310); A('  use radiator = part("radiator.part")'); A('  joint j_radiator = fixed(radiator_place, radiator.base, same_way: true)')
    for e,y,z,sp,ch,x0 in(('rear',1562,275+7,308,280,None),('front',-1206,278+7,224,250,None)):
        for s in('left','right'):
            x={'rear':236,'front':334}[e]; X=x if s=='right' else -x-sp
            fr(f'flap_axis_{e}_{s}',X,y,z-7,'x'); A(f'  use flap_{e}_{s} = part("flap.part", span: {sp} mm, chord: {ch} mm)')
            A(f'  joint flap_{e}_{s}_turn = revolute(flap_axis_{e}_{s}, flap_{e}_{s}.hinge, same_way: true, limit: 0..45 deg)')
    A('}'); return '\n'.join(x for x in a if 'disc_place' not in x and 'frame centre_' not in x)+'\n'
def write(folder,skins,motor):
    os.makedirs(folder,exist_ok=True)
    for n,t in files(skins): open(f'{folder}/{n}.txt','w').write(t)
    open(f'{folder}/main.asm.txt','w').write(main_asm())
    for f in os.listdir(motor):
        if f.endswith('.part.txt') or f=='unit.asm.txt': shutil.copy(f'{motor}/{f}',f'{folder}/{f}')
    shutil.copy(f'{motor}/main.asm.txt',f'{folder}/motor.asm.txt')
    json.dump({"v":1,"createdOnFiles":{"v":1,"at":"2026-12-28T21:40:00Z"},"title":"Coche de 1200 hp para dos","units":"engineering","couldInjure":True,"risks":["weight","injury"],"suggest":[{"title":"Try it","about":"Verlo acelerar en una pista"},{"title":"Explore range","about":"Estimate: gasto según la velocidad"},{"title":"Stress beams","about":"¿Aguantan los puentes entre cascos?"}]},open(f'{folder}/design.json','w'),ensure_ascii=False)
    json.dump({"title":"New body that turns, and a wing that moves by itself","reason":""},open(f'{folder}/change.json','w'))
if __name__=='__main__': write(sys.argv[1],sys.argv[2],sys.argv[3])
