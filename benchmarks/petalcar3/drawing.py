"""Writes the two-seat electric car as a 3D Builds project. mm; x right, y backwards (0 = 2.4 m behind the nose), z up from the road."""
import json,os,shutil,sys
REST=(184.6,20,420)
XF,XR,HF,HR=-1450,1250,117.5,147.5
YTS={'front':815,'rear':800}; RS={'front':330,'rear':350}; KP=765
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
    for n,h,rim in(('front',HF,235),('rear',HR,255)):
        R=RS[n]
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
        YT,R=YTS[n],RS[n]; xi=YT-h+30; z=R-8
        b0=box('upright',xi-20,y-46,z-70,xi+12,y+46,z+70,8)
        e=xi-8 if n=='rear' else xi-26
        b=b0 if n=='rear' else ''
        # why: the lower arm carries the wheel through its bending, so it is two boxes, one on each side of the drive shaft
        for k,sg in(('a',-1),('b',1)):
            b+=box(f'arm_{k}',inner,y+sg*70-25,z-38,e,y+sg*70+25,z+2,5)+tube(f'link_{k}',[(e,y+sg*36,z+28),(inner,y+sg*78,z+28)],20)
        b+=box('arm_foot',e-24,y-95,z-38,e,y+95,z-16,4)+''.join(tube(f'pivot_{k}',[(inner,y+sg*52,z+26),(inner,y+sg*86,z+26)],22)+tube(f'pivot_low_{k}',[(inner,y+sg*36,z-18),(inner,y+sg*96,z-18)],30) for k,sg in(('a',-1),('b',1)))
        if n=='front':
            # why: the brake disc and the caliper turn with the wheel, so the arms narrow towards the ball joints and the caliper sits on top
            pl=lambda q:', '.join(f'[{u} mm, {y+w} mm]' for u,w in q); b=''
            for k,sg in(('a',-1),('b',1)):
                b+=f'  sketch arm_{k}_s on xy(284 mm) {{ o = polygon([{pl([(inner,sg*45),(inner,sg*95),(640,sg*92),(664,sg*62),(664,sg*45)])}]) }}\n  arm_{k} = extrude(arm_{k}_s, 40 mm)\n'
                b+=tube(f'link_{k}',[(e,y+sg*20,372),(inner,y+sg*78,350)],20)
            b+=f'  sketch foot_s on xy(266 mm) {{ o = polygon([{pl([(600,-94),(640,-92),(664,-62),(e,-24),(e,24),(664,62),(640,92),(600,94)])}]) }}\n  arm_foot = extrude(foot_s, 24 mm)\n'
            b+=''.join(tube(f'pivot_{k}',[(inner,y+sg*52,348),(inner,y+sg*86,348)],22)+tube(f'pivot_low_{k}',[(inner,y+sg*36,304),(inner,y+sg*96,304)],30) for k,sg in(('a',-1),('b',1)))
        if n=='rear':
            b+=f'  sketch shaft_s on yz({xi+20} mm) {{ o = circle(d: 62 mm, center: [{y} mm, {z} mm]) }}\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
        elif 0: b+=f'  sketch shaft_s on yz({e+10} mm) {{ o = circle(d: 62 mm, center: [{y} mm, {z} mm]) }}\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
        F.append(part(f'corner_{n}',f'Arms and upright, {n}','"Ti-6Al-4V"','#8d9499','made by forge then machine then weld',b+BASE))
        s0=-1 if n=='front' else 1
        b=tube('rod',[(0,0,0),(0,250,0)],14)+tube('body',[(0,0,0),(0,130,0)],40)+tube('spring',[(0,60,0),(0,200,0)],56,wall=8)
        if n=='front': F.append(part('damper','Spring and damper, lying in the cabin wall','"300M steel" (density: 3500 kg/m3)','#d9a441','bought',b+BASE))
    for n,x0,x1 in(('front',150,YTS['front']-HF+34),('rear',112,YTS['rear']-HR+40)):
        F.append(part(f'shaft_{n}',f'Drive shaft, {n}','"300M steel" (density: 7830 kg/m3)','#aab2b8','made by turn',rev('bar',[(x0+45,0),(x0+45,15),(x1-45,15),(x1-45,0)])+rev('joint_in',[(x0,0),(x0,30),(x0+58,28),(x0+70,15),(x0+70,0)])+rev('joint_out',[(x1,0),(x1,24),(x1-40,28),(x1-66,15),(x1-66,0)])+AX))
    b=box('body',-44,-30,-66,-26,30,66,6)+tube('steering_arm',[(-35,10,60),(-59.5,140,118)],18)+tube('ball_up',[(-62,0,50),(-40,0,50)],16)+tube('ball_low',[(-62,0,-44),(-40,0,-44)],22)
    b+='  sketch shaft_s on yz(-10 mm) { o = circle(d: 58 mm) }\n  shaft_way = cut(shaft_s, depth: 60 mm)\n'
    F.append(part('upright_front','Front upright, turns with the wheel','"Ti-6Al-4V"','#8d9499','made by forge then machine',b+BASE))
    F.append(part('rack','Steering rack with its tie rods','"300M steel" (density: 7830 kg/m3)','#aab2b8','made by turn',tube('bar',[(-202,85,0),(202,85,0)],22,wall=5)+tube('tie_r',[(202,85,0),(705.5,140,0)],16,wall=3)+tube('tie_l',[(-202,85,0),(-705.5,140,0)],16,wall=3)+BASE+'\n  frame slide = place(origin: [0, 0, 0], z: [1, 0, 0], x: [0, 1, 0])\n'))
    F.append(part('rack_case','Housing of the steering rack','"6061-T6"','#596069','made by machine',tube('case',[(-120,85,0),(120,85,0)],44,wall=10)+tube('motor_s',[(-60,85,44),(60,85,44)],50)+BASE))
    # wing
    F.append(part('wing_post','Posts of the rear wing, fixed','"Carbon fibre" (density: 1550 kg/m3)','#24272b','made by layup','  shape = import("wing_post.stl")\n'+BASE))
    F.append(part('wing','Half of the rear wing','"Carbon fibre and foam" (density: 420 kg/m3)','#24272b','made by layup','  shape = import("wing.stl")\n  frame hinge = place(origin: [0, 0, 0], z: [1, 0, 0], x: [0, 1, 0])\n'))
    # battery: one box in the middle, behind the fire wall. The box can be changed for another source of energy
    # why: the lid opens to the sky and the pipe leads the gas under the tail, both away from the people
    b=box('floor_plate',-465,61,132,465,523,138)+box('lid',-465,61,435,465,523,439)
    # why: a frame of hollow walls, 18 mm deep, holds the box if the car stops at 50 g
    for i,(u,w) in enumerate(((61,64),(76,79),(505,508),(520,523))): b+=box(f'wall_x{i}',-465,u,138,465,w,435)
    for i,(u,w) in enumerate(((-465,-462),(-450,-447),(447,450),(462,465))): b+=box(f'wall_y{i}',u,61,138,w,523,435)
    F.append(part('battery_case','Battery box','"6061-T6"','#b9c0c4','made by machine then weld',b+BASE))
    # rough: this density puts the water, the walls between the cells and the bars of copper inside the cells
    F.append(part('battery','Battery: 460 six-sided cells in two floors','"Lithium cells, water and bars" (density: 2820 kg/m3)','#3f7f74','made by weld as "Laser welding"','  shape = import("battery_cells.stl")\n'+BASE))
    F.append(part('gas_pipe','Pipe for the gas of a burning cell, to the underside of the tail','"Stainless steel" (density: 7900 kg/m3)','#c9b458','made by weld',tube('pipe_r',[(395,536,287),(395,640,250),(330,900,215),(330,1560,245),(330,1650,170)],70,bend=45,wall=1.5)+tube('pipe_l',[(-395,536,287),(-395,640,250),(-330,900,215),(-330,1560,245),(-330,1650,170)],70,bend=45,wall=1.5)+BASE))
    for n,t,m,c,mk in(('core','Crushable core of the side','"Aluminium honeycomb" (density: 110 kg/m3)','#d8cfa8','bought'),('cell','Rigid cell: floor, box sills, bulkheads and fire wall','"Carbon fibre and foam" (density: 560 kg/m3)','#55606a','made by layup'),('hoops','Steel tubes of the roof','"300M steel" (density: 1230 kg/m3)','#8d9499','made by weld')):
        F.append(part(n,t,m,c,mk,f'  shape = import("{n}.stl")\n'+BASE))
    # crash boxes: tubes that fold, and the beams that join them
    b=box('beam',-450,-2300,370,450,-2250,428,10)+''.join(box(f'tube_{k}_{i}',sg*295-52+3*(3-i),-2250+i*170,350-3*i,sg*295+52-3*(3-i),-2250+i*170+168,430+3*i,14) for k,sg in(('l',-1),('r',1)) for i in range(4))
    F.append(part('crash_front','Front beam and crush tubes','"Carbon fibre" (density: 300 kg/m3)','#8a6f3a','made by layup',b+BASE))
    b=box('beam',-560,2215,430,560,2255,520,10)+''.join(box(f'tube_{k}_{i}',sg*300-60+3*i,1500+i*177,420,sg*300+60-3*i,1500+i*177+175,530-3*i,14) for k,sg in(('l',-1),('r',1)) for i in range(4))
    F.append(part('crash_rear','Rear beam and crush tubes','"Carbon fibre" (density: 300 kg/m3)','#8a6f3a','made by layup',b+BASE))
    F.append(part('seat','Seat','"Carbon fibre and foam" (density: 300 kg/m3)','#3b3f45','made by layup then sew','  shape = import("seat.stl")\n'+BASE))
    b='''  sketch rim_s on xz { o = round(circle(r: 172 mm) - circle(r: 144 mm), 4 mm) }
  rim = extrude(rim_s, 26 mm)
  sketch hub_s on xz { o = rect(300 mm, 44 mm, corner: 10 mm) + circle(r: 62 mm) }
  hub = extrude(hub_s, 24 mm)
  column = tube(along: [[0, -20 mm, 0], [0, -420 mm, -100 mm], [0, -640 mm, -212 mm]], d: 30 mm, bend: 60 mm)
'''
    F.append(part('steering_wheel','Steering wheel, column and place of the air bag','"Magnesium AZ91" (density: 1810 kg/m3)','#6b7480','made by cast then machine',b+BASE))
    b=box('body',-470,-1040,606,470,-985,632,8)+box('panel_driver',-352,-985,640,-195,-975,705,5)+box('panel_middle',-120,-985,560,120,-975,690,5)
    F.append(part('screen','Dashboard and screens','"Polycarbonate" (density: 420 kg/m3)','#1b2228','made by mold',b+BASE))
    # shield between the rear motor and the passenger
    F.append(part('burst_shield','Shield ahead of the rear motor','"Aramid and epoxy" (density: 1400 kg/m3)','#c9b458','made by layup','''  // why: the rotors spin in the plane of the passenger's back; this wall is meant to catch pieces that fly forwards
  sketch s on yz(-112 mm) { o = path([1114.5 mm, 236.1 mm], arc([1185.6 mm, 501.5 mm], through: [1083.9 mm, 386.5 mm]), line([1177.3 mm, 521.9 mm]), arc([1097.1 mm, 222.6 mm], through: [1062.6 mm, 392.2 mm])) }
  wall = extrude(s, 224 mm)
'''+BASE))
    # power electronics, cooling, front motors
    b=box('case',-200,640,205,200,860,277,16)+''.join(box(f'fin_{i}',-190+i*40,655,277,-182+i*40,845,287) for i in range(10))
    F.append(part('inverter','Inverters of the rear motor','"6061-T6"','#d9593d','made by machine',b+BASE))
    b=''.join(rev(f'can_{i}',[(s*18,20),(s*18,104),(s*30,114),(s*62,114),(s*74,104),(s*74,60),(s*148,46),(s*148,20)] if s>0 else [(s*18,20),(s*148,20),(s*148,46),(s*74,60),(s*74,104),(s*62,114),(s*30,114),(s*18,104)]) for i,s in enumerate((-1,1)))+rev('wall',[(-20,20),(-20,110),(20,110),(20,20)])
    F.append(part('front_motors','Pair of small petal motors, front','"7075-T6" (density: 2810 kg/m3)','#9fb0bd','made by machine',b+AX))
    b=rev('body',[(110,30),(110,72),(126,80),(144,80),(150,60),(150,30)])
    F.append(part('radiator','Radiator','"6061-T6"','#8fa3ad','made by braze',box('core',-105,-26,-60,105,0,60,6)+''.join(box(f'tank_{i}',a,-30,-66,a+14,4,66,4) for i,a in enumerate((-112,98)))+BASE))
    # skins
    L='"Carbon fibre and foam" (density: 90 kg/m3)'; P='"Polycarbonate" (density: 1200 kg/m3)'
    for n,t,m,c,mk in(('skin_upper','Painted body',L,'#0a35c0','made by layup'),('skin_lower','Splitter, sills, tail panel and diffuser',L,'#17191c','made by layup'),('windscreen','Windscreen, laminated glass','"Glass" (density: 1166 kg/m3)','#5d6b78','bought'),('light_front','Main lights',P,'#f4fbff','bought'),('light_dark','Pockets of the main lights',L,'#0c0d0f','made by mold'),('light_tail','Rear lights',P,'#e2382b','bought')):
        rest='' if n!='skin_upper' else f'  // rough: the calculated weight of the whole empty car less that of the parts drawn here, so that the scenes move the right weight\n  mass {REST[0]} kg\n  com [0, {REST[1]} mm, {REST[2]} mm]\n'
        F.append(part(n,t,m,c,mk,f'  shape = import("{n}.stl")\n'+BASE,rest))
    for n,t,m,c,mk in(('door','Door with its side beam','"Carbon fibre and foam" (density: 700 kg/m3)','#0a35c0','made by layup'),('door_trim','Lower panel of the door, and mirror',L,'#17191c','made by layup'),('door_glass','Side window','"Glass" (density: 900 kg/m3)','#5d6b78','bought')):
        F.append(part(n,t,m,c,mk,f'  shape = import("{n}.stl")\n'+BASE))
    return F
def main_asm():
    a=['partdown 3','assembly "Two-seat electric car, 1200 hp, third body" {','  // x right, y backwards, z up from the road; the nose is at y = -2400 mm']
    A=a.append
    A('  use skin_upper = part("skin_upper.part")')
    def fr(n,x,y,z,ax='z'):
        v={'z':'z: [0, 0, 1]','x':'z: [1, 0, 0], x: [0, 1, 0]','-x':'z: [-1, 0, 0], x: [0, 1, 0]'}[ax]; A(f'  frame {n} = place(origin: [{x} mm, {y} mm, {z} mm], {v})')
    A('  joint j_skin = fixed(world, skin_upper.base, same_way: true)')
    for n in('skin_lower','windscreen','light_front','light_dark','light_tail','cell','hoops','crash_front','crash_rear','screen','inverter','burst_shield','battery_case','battery','gas_pipe'):
        A(f'  use {n} = part("{n}.part")'); A(f'  joint j_{n} = fixed(skin_upper.base, {n}.base, same_way: true)')
    for s,m,g in(('left',', mirror: yz',-1),('right','',1)):
        fr(f'door_axis_{s}',g*915,-985,0)
        for n in('door','door_trim','door_glass'): A(f'  use {n}_{s} = part("{n}.part"{m})')
        A(f'  joint door_open_{s} = revolute(door_axis_{s}, door_{s}.base, same_way: true, limit: '+('0..70 deg)' if g<0 else '-70..0 deg)'))
        for n in('door_trim','door_glass'): A(f'  joint j_{n}_{s} = fixed(door_{s}.base, {n}_{s}.base, same_way: true)')
        for n in('core','seat'): fr(f'{n}_place_{s}',0,0,0); A(f'  use {n}_{s} = part("{n}.part"{m})'); A(f'  joint j_{n}_{s} = fixed({n}_place_{s}, {n}_{s}.base, same_way: true)')
    for e,y,h in(('front',XF,HF),('rear',XR,HR)):
        R=RS[e]
        for s,x in(('left',-YTS[e]),('right',YTS[e])):
            k=f'{e}_{s}'; m=', mirror: yz' if s=='left' else ''
            if e=='rear': fr(f'axle_{k}',x,y,R-8,'x')
            o=(lambda d:f'place(origin: [0, 0, {d} mm], z: [0, 0, -1], x: [1, 0, 0])') if m else (lambda d:f'place(origin: [0, 0, {d} mm], z: [0, 0, 1])')
            if e=='front':
                kp=KP if x>0 else -KP; fr(f'kingpin_{s}',kp,y,R-8); A(f'  use upright_{s} = part("upright_front.part"{m})')
                A(f'  joint steer_{s} = revolute(kingpin_{s}, upright_{s}.base, same_way: true, limit: -40..40 deg)')
                A(f'  use tyre_{k} = part("tyre_{e}.part"{m})'); hub=f'place(origin: [{x-kp} mm, 0, 0], z: [1, 0, 0], x: [0, 1, 0])'
                A(f'  joint wheel_{k} = revolute(upright_{s}.base, tyre_{k}.base, same_way: true, offset_a: {hub})')
            else: A(f'  use tyre_{k} = part("tyre_{e}.part"{m})'); A(f'  joint wheel_{k} = revolute(axle_{k}, tyre_{k}.base, same_way: true)')
            A(f'  use rim_{k} = part("rim_{e}.part"{m})'); A(f'  joint j_rim_{k} = fixed(tyre_{k}.base, rim_{k}.base, same_way: true, offset_a: {o(0)})')
            A(f'  use disc_{k} = part("disc.part"{m})'); d=-(h-58) if s=='right' else h-58
            A(f'  joint j_disc_{k} = fixed(tyre_{k}.base, disc_{k}.base, same_way: true, offset_a: {o(d)})')
            A(f'  use shaft_{k} = part("shaft_{e}.part"{m})')
            if e=='rear': A(f'  joint j_shaft_{k} = fixed(tyre_{k}.base, shaft_{k}.base, same_way: true, offset_a: {o(-x)})')
            else: fr(f'shaft_place_{k}',0,y,R-8,'-x' if m else 'x'); A(f'  joint j_shaft_{k} = fixed(shaft_place_{k}, shaft_{k}.base, same_way: true)')
            cx=x+d; A(f'  use caliper_{k} = part("caliper.part"{m})')
            if e=='rear': fr(f'caliper_place_{k}',cx,y,R-8,'-x' if m else 'x'); A(f'  joint j_caliper_{k} = fixed(caliper_place_{k}, caliper_{k}.base, same_way: true)')
            else: A(f'  joint j_caliper_{k} = fixed(upright_{s}.base, caliper_{k}.base, same_way: true, offset_a: place(origin: [{cx-kp} mm, 0, 0], z: [{-1 if m else 1}, 0, 0], x: [0, 0, -1]))')
            fr(f'corner_place_{k}',0,0,0)
            A(f'  use corner_{k} = part("corner_{e}.part"{m})'); A(f'  joint j_corner_{k} = fixed(corner_place_{k}, corner_{k}.base, same_way: true)')
    A(f'  frame rack_place = place(origin: [0, {XF} mm, 440 mm], z: [1, 0, 0], x: [0, 1, 0])')
    A('  use rack_case = part("rack_case.part")'); fr('rack_body',0,XF,440); A('  joint j_rack_case = fixed(rack_body, rack_case.base, same_way: true)')
    A('  use rack = part("rack.part")'); A('  joint rack_slide = prismatic(rack_place, rack.slide, same_way: true, follows: steer_right, ratio: -2.3 mm/deg)')
    fr('wing_place',0,2060,1170); A('  use wing_post = part("wing_post.part")'); A('  joint j_wing_post = fixed(wing_place, wing_post.base, same_way: true)')
    for s,m,z in(('right','','1'),('left',', mirror: yz','-1')):
        A(f'  use wing_{s} = part("wing.part"{m})'); A(f'  joint wing_{s}_turn = revolute(wing_post.base, wing_{s}.hinge, same_way: true, offset_a: place(origin: [0, 0, 0], z: [{z}, 0, 0], x: [0, 1, 0]), limit: '+('0..60 deg)' if s=='right' else '-60..0 deg)'))
    for k,x,y,z in(('front_left',-150,-1780,415),('front_right',150,-1780,415),('rear_left',-215,900,440),('rear_right',215,900,440)):
        fr(f'damper_place_{k}',x,y,z); A(f'  use damper_{k} = part("damper.part")'); A(f'  joint j_damper_{k} = fixed(damper_place_{k}, damper_{k}.base, same_way: true)')
    fr('wheel_place',-330,-700,655); A('  use steering_wheel = part("steering_wheel.part")'); A('  joint j_steering_wheel = fixed(wheel_place, steering_wheel.base, same_way: true)')
    fr('front_drive',0,XF,RS['front']-8,'x'); A('  use front_motors = part("front_motors.part")'); A('  joint j_front = fixed(front_drive, front_motors.base, same_way: true)')
    fr('rear_drive',0,XR,RS['rear']-8,'x'); A('  use motor = assembly("motor.asm")'); A('  joint j_motor = fixed(rear_drive, motor.wall.base, same_way: true)')
    for i,x in enumerate((-112,112)): fr(f'radiator_place_{i}',x,-1990,285); A(f'  use radiator_{i} = part("radiator.part")'); A(f'  joint j_radiator_{i} = fixed(radiator_place_{i}, radiator_{i}.base, same_way: true)')
    A('}'); return '\n'.join(a)+'\n'
def write(folder,skins,motor):
    os.makedirs(folder,exist_ok=True)
    for n,t in files(skins): open(f'{folder}/{n}.txt','w').write(t)
    open(f'{folder}/main.asm.txt','w').write(main_asm())
    for f in os.listdir(motor):
        if f.endswith('.part.txt') or f=='unit.asm.txt': shutil.copy(f'{motor}/{f}',f'{folder}/{f}')
    shutil.copy(f'{motor}/main.asm.txt',f'{folder}/motor.asm.txt')
    json.dump({"v":1,"createdOnFiles":{"v":1,"at":"2026-12-29T04:30:00Z"},"title":"Coche de 1200 hp para dos","units":"engineering","couldInjure":True,"risks":["weight","injury"],"suggest":[{"title":"Try it","about":"Verlo acelerar en una pista"},{"title":"Explore range","about":"Estimate: gasto según la velocidad"},{"title":"Stress hoops","about":"¿Aguanta el techo un vuelco?"}]},open(f'{folder}/design.json','w'),ensure_ascii=False)
    json.dump({"title":"One wide body, two seats side by side, battery in the middle","reason":""},open(f'{folder}/change.json','w'))
if __name__=='__main__': write(sys.argv[1],sys.argv[2],sys.argv[3])
