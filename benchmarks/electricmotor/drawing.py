"""Writes the Partdown files of the complete machine from the frozen design."""
import sys
import numpy as np
from . import petal
from .design import *
P=sys.argv[1]+'/'; d=D(); g=d['g']; rm,w,tm,tc,b=X[:5]; ri,ro=rm-w/2,rm+w/2
f,r1,r2=petal.curve(d['v'],ri,ro,16)
r=np.concatenate([np.linspace(r1,r1+.012,7),np.linspace(r1+.018,r2-.016,5),np.linspace(r2-.0115,r2,7)])
th=f(r); c=1/np.sqrt(1+(r*f.derivative()(r))**2); hz=g['NA']/.43/(2*np.pi*r*c)
hw=np.radians(.42*3.75)
def pts(R,T): return ', '.join(f'[{a*1e3*np.cos(t):.3f} mm, {a*1e3*np.sin(t):.3f} mm]' for a,t in zip(R,T))
ra=np.linspace(r1,r2,23); ca=1/np.sqrt(1+(ra*f.derivative()(ra))**2); ha=g['NA']/.43/(2*np.pi*ra*ca)
mp=d['parts']; mw=(mp['copper']+mp['resin and oil in the winding'])/6*1e3
for k,(n,col) in enumerate((('a','#c8662b'),('b','#e0a03a'),('c','#a83f3f'))):
    re=np.r_[r[0]-.0006,r,r[-1]+.0006]; te=np.r_[th[0]+(th[0]-th[1])/(r[1]-r[0])*.0006,th,th[-1]+(th[-1]-th[-2])/(r[-1]-r[-2])*.0006]; left=list(zip(re,te+hw)); right=list(zip(re,te-hw))[::-1]; q=left+right
    e=th[0]
    open(P+f'petals_{n}.part.txt','w').write(f'''partdown 3
part "Winding phase {n.upper()}" {{
  // why: the curve, width and thickness come from the search in benchmarks/electricmotor, so edit them there
  // rough: each petal stands for a flat ribbon of twisted fine strands with 0.35 mm oil channels, drawn as one solid
  material "Copper litz in resin" (density: 4000 kg/m3)
  mass {mw:.0f} g
  color "{col}"
  made by "winding litz ribbon" then glue
  let shift = {k*3.75} deg
  let petal = [{pts([a for a,_ in q],[t for _,t in q])}]
  let outer_shape = [{', '.join(f'[{a*1e3:.3f} mm, {-h*1e3:.3f} mm]' for a,h in zip(ra,ha))}, {', '.join(f'[{a*1e3:.3f} mm, {h*1e3:.3f} mm]' for a,h in list(zip(ra,ha))[::-1])}]
  sketch front_plan on xy(17.1 mm) {{
    one = turn(polygon(petal), shift)
    outline = spin(one, count: 32)
  }}
  front = extrude(front_plan, 5 mm)
  sketch back_plan on xy(16.9 mm) {{
    one = turn(mirror(polygon(petal), across: x), shift)
    outline = spin(one, count: 32)
  }}
  back = extrude(back_plan, 5 mm, down: true)
  sketch joint_plan on xy(17 mm) {{
    band = circle(r: {r2*1e3+1:.3f} mm) - circle(r: {r2*1e3-.5:.3f} mm) + (circle(r: {r1*1e3+.5:.3f} mm) - circle(r: {r1*1e3-1:.3f} mm))
    ray = turn(polygon([[0, 0], [{200*np.cos(hw*.98):.3f} mm, {200*np.sin(hw*.98):.3f} mm], [{200*np.cos(hw*.98):.3f} mm, {-200*np.sin(hw*.98):.3f} mm]]), shift + {np.degrees(e):.4f} deg)
    outline = band & spin(ray, count: 32)
  }}
  joints = extrude(joint_plan, 0.24 mm, both: true)
  sketch envelope on xz {{ outline = move(polygon(outer_shape), by: [0, 17 mm]) }}
  shape = cut(envelope, axis: y, outside: true)
  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])
}}
''')
zin=lambda x:(tc/2*(rm/x)**.8+.0016)*1e3
zb=(tc/2+.0016+tm)*1e3; zo=zb+d['tp']*1e3; rh=d['rh']*1e3
R=np.linspace(ri,ro,4)*1e3
sec=', '.join(f'[{x:.2f} mm, {zin(x/1e3):.3f} mm]' for x in R)
# 8 blocks per pole pair; direction turns 45 deg per block. up, down, and six leaning ones
for name,title,ks,col in (('magnets_up','Magnet blocks, field up',[0],'#c0392b'),('magnets_down','Magnet blocks, field down',[4],'#2c5aa0'),('magnets_lean','Magnet blocks, field leaning',[1,2,3,5,6,7],'#8b8f96')):
    s=''
    for j,k in enumerate(ks):
        s+=f'''  first_{j} = revolve(section_{j}, axis: y, angle: 2.75 deg)
  row_{j} = spin(first_{j}, count: 16, about: z)
'''
    sk=''.join(f'''  sketch section_{j} on place(origin: [0, 0, 0], z: [{np.sin(np.radians(k*2.8125)):.6f}, {-np.cos(np.radians(k*2.8125)):.6f}, 0], x: [{np.cos(np.radians(k*2.8125)):.6f}, {np.sin(np.radians(k*2.8125)):.6f}, 0]) {{ outline = polygon([{sec}, [{ro*1e3:.2f} mm, {zb:.3f} mm], [{ri*1e3:.2f} mm, {zb:.3f} mm]]) }}
''' for j,k in enumerate(ks))
    open(P+name+'.part.txt','w').write(f'''partdown 3
part "{title}" {{
  // why: 8 blocks per pole pair turn the field in 45 degree steps, so the strong side faces the winding without iron
  material "Sintered NdFeB, dysprosium diffused" (density: 7600 kg/m3)
  color "{col}"
  made by grind
{sk}{s}  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])
}}
''')
print('zb',zb,'zo',zo,'rh',rh,'edge',zin(ri),zin(ro),'hz ends',hz[0],hz[-1],'mw',mw)
def W(n,t): open(P+n,'w').write('partdown 3\n'+t.strip()+'\n')
W('carbon_plate.part.txt',f'''part "Carbon back plate" {{
  material "Carbon fibre laminate" (density: 1600 kg/m3)
  color "#26282b"
  made by layup then machine
  sketch section on xz {{ outline = polygon([[79.5 mm, {zb:.3f} mm], [{ro*1e3+.0:.2f} mm, {zb:.3f} mm], [{ro*1e3:.2f} mm, {zo:.3f} mm], [79.5 mm, {zo:.3f} mm]]) }}
  plate = revolve(section, axis: y)
  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])
}}''')
W('carbon_hoop.part.txt',f'''part "Carbon hoop" {{
  // why: it carries the pull of the spinning magnets, so its fibres run round and it has no holes
  material "Wound carbon fibre" (density: 1600 kg/m3)
  color "#3a3f46"
  made by "filament winding" then grind
  sketch section on xz {{ outline = polygon([[{ro*1e3+.02:.2f} mm, 4.4 mm], [{rh:.2f} mm, 4.4 mm], [{rh:.2f} mm, {zo:.3f} mm], [{ro*1e3+.02:.2f} mm, {zo:.3f} mm]]) }}
  hoop = revolve(section, axis: y)
  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])
}}''')
B='  frame base = place(origin: [0, 0, 0], z: [0, 0, 1])\n}'
def rev(polys,ax='xz'):
    return ' + '.join('polygon(['+', '.join(f'[{a} mm, {b} mm]' for a,b in p)+'])' for p in polys)
def box(a,b,c,e): return [(a,c),(b,c),(b,e),(a,e)]
W('hub.part.txt','''part "Rotor hub" {
  material "Ti-6Al-4V"
  color "#9aa3ad"
  made by machine
  sketch section on xz { outline = '''+rev([box(76,79.5,17-12.838,17+12.838),box(26,77,4.5,6.7),box(23.5,30.5,2.6,11.9)])+''' }
  body = revolve(section, axis: y)
  sketch window on xy(7 mm) { hole_shape = circle(d: 24 mm, center: [54 mm, 0])
    outline = spin(hole_shape, count: 8) }
  windows = cut(window, depth: 4 mm)
  frame low = place(origin: [0, 0, 17 mm], z: [0, 0, 1], x: [1, 0, 0])
  frame high = place(origin: [0, 0, 17 mm], z: [0, 0, -1], x: [cos(11.25 deg), sin(11.25 deg), 0])
'''+B)
W('sun.part.txt','''part "Sun gear" {
  // why: 30, 52, 13 and 54 teeth let three equal planets mesh at equal spacing
  material "Carburised gear steel" (density: 7850 kg/m3)
  color "#c9a227"
  made by machine then heat_treat then grind
  sketch flange_plan on xy(12 mm) { disc = circle(r: 30 mm) }
  flange = extrude(flange_plan, 2.5 mm)
  sketch teeth_plan on xy(14.5 mm) { teeth = gear(30, module: 1 mm, arcs: true, backlash: 0.05 mm) }
  teeth = extrude(teeth_plan, 22.5 mm)
  sketch tail_plan on xy(37 mm) { tail = circle(r: 8.5 mm) }
  tail = extrude(tail_plan, 12.5 mm)
  sketch bore_plan on xy(12 mm) { bore = circle(r: 5 mm) }
  bore = cut(bore_plan)
'''+B)
W('planet.part.txt','''part "Stepped planet" {
  material "Carburised gear steel" (density: 7850 kg/m3)
  color "#e07b39"
  made by machine then heat_treat then grind
  sketch big_plan on xy { big = gear(52, module: 1 mm, arcs: true, backlash: 0.05 mm, turn: 3.4615385 deg) }
  big = extrude(big_plan, 22 mm)
  sketch small_plan on xy(22 mm) { small = gear(13, module: 2 mm, arcs: true, shift: 0.25, backlash: 0.08 mm) }
  small = extrude(small_plan, 30 mm)
  // why: it turns on its own journal at one end and round a fixed stub at the other, since a thin pin right through it bent too much
  sketch journal_plan on xy(52 mm) { journal = circle(r: 8 mm) }
  journal = extrude(journal_plan, 12.4 mm)
  bore = hole(big.bottom, at: [0, 0], d: 26 mm, depth: 16 mm)
'''+B)
W('needles.part.txt','''part "Planet needle bearing" {
  // rough: a plain sleeve stands for the caged rollers
  material "Bearing steel" (density: 7800 kg/m3)
  mass 32 g
  color "#d5d8dc"
  bought
  param inner_radius = 10 mm in 6..12 mm
  param start = 0.6 mm in 0..70 mm
  param length = 13.6 mm in 5..30 mm
  sketch p on xy(start) { ring_shape = circle(r: inner_radius + 3 mm) - circle(r: inner_radius) }
  sleeve = extrude(p, length)
'''+B)
W('ring_gear.part.txt','''part "Ring gear" {
  material "Nitrided gear steel" (density: 7850 kg/m3)
  color "#7d8791"
  made by machine then heat_treat
  sketch p on xy(37.7 mm) { outline = circle(r: 60 mm) - gear(54, module: 2 mm, inside: true, arcs: true, shift: 0.25, backlash: 0.08 mm) }
  body = extrude(p, 30 mm)
'''+B)
W('carrier_inner.part.txt','''part "Planet carrier, inner half" {
  material "Ti-6Al-4V"
  color "#6f8f8a"
  made by machine
  sketch p on xy(9 mm) { outline = circle(r: 52 mm) - circle(r: 32.5 mm) }
  plate = extrude(p, 4 mm)
  sketch posts on xy(12 mm) { post = circle(r: 6 mm, center: [22 mm, 38.105 mm])
    outline = spin(post, count: 3) }
  struts = extrude(posts, 56 mm)
  sketch stub_plan on xy(12 mm) { outline = repeat(circle(r: 10 mm), at: [[41 mm, 0], [-20.5 mm, 35.507 mm], [-20.5 mm, -35.507 mm]]) }
  stubs = extrude(stub_plan, 17.5 mm)
'''+B)
W('carrier_outer.part.txt','''part "Planet carrier, output half" {
  // why: it turns 8.2 times slower than the rotor and drives one wheel
  material "Ti-6Al-4V"
  color "#4f7d76"
  made by machine
  sketch s on xz { outline = '''+rev([box(15,18,41,69),box(20,29.5,79,103),box(15,53.5,68,80)])+''' }
  body = revolve(s, axis: y)
  sketch pin_plan on xy(82 mm) { outline = repeat(circle(r: 11 mm), at: [[41 mm, 0], [-20.5 mm, 35.507 mm], [-20.5 mm, -35.507 mm]]) }
  pin_holes = cut(pin_plan, depth: 16 mm)
  frame pin_0 = place(origin: [41 mm, 0, 15.2 mm], z: [0, 0, 1], x: [1, 0, 0])
  frame pin_1 = place(origin: [-20.5 mm, 35.507 mm, 15.2 mm], z: [0, 0, 1], x: [-0.5, 0.8660254, 0])
  frame pin_2 = place(origin: [-20.5 mm, -35.507 mm, 15.2 mm], z: [0, 0, 1], x: [-0.5, -0.8660254, 0])
'''+B)
W('output_flange.part.txt','''part "Output flange" {
  // rough: the wheel shaft joint of the chosen car decides the real bolt pattern
  material "Ti-6Al-4V"
  color "#3f6e67"
  made by machine
  sketch s on xz { outline = '''+rev([box(20,45,103,109)])+''' }
  body = revolve(s, axis: y)
  bolts = hole(body.top, at: ring(center: [0, 0], d: 74 mm, count: 6), d: 8.5 mm)
'''+B)
for n,t,ri_,ro_,z0,z1,m in (('bearing_main','Rotor bearing, ceramic balls',15,23.5,2.7,11.7,45),('bearing_tail','Tail bearing',8.5,15,41.5,48.5,16),('bearing_out','Output bearing',29.5,39,82.8,92.8,105)):
    k=(ro_-ri_)*.3; zc=(z0+z1)/2; rb=(ro_-ri_)*.27; rc=(ri_+ro_)/2; nb=int(2*np.pi*rc/(2.7*rb))
    W(n+'.part.txt',f'''part "{t}" {{
  // rough: standard size, drawn without its cage
  material "Bearing steel" (density: 7800 kg/m3)
  mass {m} g
  color "#dfe3e6"
  bought
  sketch s on xz {{ outline = polygon([[{ri_} mm, {z0} mm], [{ri_+k} mm, {z0} mm], [{ri_+k} mm, {z1} mm], [{ri_} mm, {z1} mm]]) + polygon([[{ro_-k} mm, {z0} mm], [{ro_} mm, {z0} mm], [{ro_} mm, {z1} mm], [{ro_-k} mm, {z1} mm]]) + circle(r: {(ro_-ri_)*.21:.2f} mm, center: [{rc} mm, {zc} mm]) }}
  races = revolve(s, axis: y)
'''+B)
W('stator_ring.part.txt','''part "Stator ring" {
  // why: it holds the petals from outside, takes the turning reaction and feeds the cooling oil
  material "7075-T6"
  color "#aeb6bf"
  made by machine then coat
  sketch s on xz { outline = '''+rev([box(140,145,1.6,31.7),box(136.95,141,13.6,20.4),box(139,145,1.6,5),box(139,145,28.3,31.7)])+''' }
  body = revolve(s, axis: y)
  sketch lug_plan on xy(1.6 mm) { lug = slot(from: [138.5 mm, 0], to: [153 mm, 0], width: 18 mm, end_width: 18 mm) - circle(r: 142 mm) - circle(d: 10.5 mm, center: [153 mm, 0])
    outline = turn(lug, -35 deg) + turn(lug, -145 deg) }
  lugs = extrude(lug_plan, 30 mm)
  sketch port_plan on xz(-142 mm) { outline = circle(d: 18 mm, center: [0, 0]) }
  frame rim_a = place(origin: [100.409 mm, 100.409 mm, 17 mm], z: [0.70710678, 0.70710678, 0], x: [0, 0, 1])
  frame rim_b = place(origin: [-100.409 mm, 100.409 mm, 17 mm], z: [-0.70710678, 0.70710678, 0], x: [0, 0, 1])
  frame rim_t = place(origin: [0, 140.5 mm, 17 mm], z: [0, 1, 0], x: [1, 0, 0])
  sketch oil_a on rim_a { boss = circle(d: 20 mm) }
  oil_in = extrude(oil_a, 16 mm)
  sketch oil_b on rim_b { boss = circle(d: 20 mm) }
  oil_out = extrude(oil_b, 16 mm)
  sketch oil_c on rim_a { bore = circle(d: 12 mm) }
  bore_in = cut(oil_c, both: true, depth: 44 mm)
  sketch oil_d on rim_b { bore = circle(d: 12 mm) }
  bore_out = cut(oil_d, both: true, depth: 44 mm)
  sketch block_plan on rim_t { block = rect(66 mm, 24 mm, corner: 4 mm) }
  block = extrude(block_plan, 10.5 mm)
'''.replace("  sketch port_plan on xz(-142 mm) { outline = circle(d: 18 mm, center: [0, 0]) }\n",'')+B)
W('terminals.part.txt','''part "Phase terminals" {
  // rough: real busbars from the petals to these posts still have to be drawn
  material "Copper"
  color "#d08a4e"
  made by machine
  sketch p on xz(-151 mm) { outline = circle(d: 11 mm, center: [-21 mm, 17 mm]) + circle(d: 11 mm, center: [0, 17 mm]) + circle(d: 11 mm, center: [21 mm, 17 mm]) }
  posts = extrude(p, 14 mm, down: true)
'''+B)
W('cover.part.txt','''part "Outer cover" {
  material "Carbon fibre laminate" (density: 1600 kg/m3)
  color "#2f3338"
  made by layup then machine
  sketch s on xz { outline = '''+rev([box(70.5,145,31.8,34),box(70.5,73.5,31.8,39.7),box(60,73.5,37.5,39.7),box(60,62.5,37.5,80.5)])+''' }
  body = revolve(s, axis: y)
  sketch rib_plan on xz { half = polygon([[72 mm, 33 mm], [138 mm, 33 mm], [138 mm, 35 mm], [73 mm, 39.7 mm]]) }
  first_rib = extrude(rib_plan, 2.4 mm, both: true)
  ribs = spin(first_rib, count: 12, about: z)
  screws = hole(body.near([142 mm, 0.5 mm, 34 mm]), at: ring(center: [0, 0], d: 284 mm, count: 12, start: 15 deg), d: 4.3 mm)
'''+B)
W('end_cap.part.txt','''part "Output bearing cap" {
  material "7075-T6"
  color "#8d969f"
  made by turn
  sketch s on xz { outline = '''+rev([box(39,62.5,80.6,82.7),box(39,42.5,80.6,102.8),box(57,60,75,82)])+''' }
  body = revolve(s, axis: y)
'''+B)
W('middle_wall.part.txt','''part "Middle wall" {
  // why: it carries both rotor bearings and keeps the two rotors independent
  material "7075-T6"
  color "#9fb0bd"
  made by machine
  sketch s on xz { outline = '''+rev([box(10,145,-1.5,1.5),box(10,15,-11.7,11.7)])+''' }
  body = revolve(s, axis: y)
  sketch window on xy(1.5 mm) { one = circle(d: 26 mm, center: [54 mm, 0])
    outline = spin(one, count: 8) }
  windows = cut(window, depth: 3 mm)
  frame side_a = place(origin: [0, 0, 0], z: [0, 0, 1], x: [1, 0, 0])
  frame side_b = place(origin: [0, 0, 0], z: [0, 0, -1], x: [-1, 0, 0])
'''+B)
# side_b: x reversed keeps the terminals and lugs: a half turn about y
fx='\n'.join(f'  joint j_{a} = fixed(ring_a.base, {a}.base, same_way: true)' for a in ('phase_a','phase_b','phase_c','cover','cap','ring_gear','terminals','out_bearing_a'))
h='\n'.join(f'''  use {n}_{s} = part("{n}.part")
  joint j_{n}_{s} = fixed(hub.{s}, {n}_{s}.base, same_way: true)''' for s in('low','high') for n in('magnets_up','magnets_down','magnets_lean','carbon_plate','carbon_hoop'))
pl='\n'.join(f'''  use planet_{i} = part("planet.part")
  use outer_needles_{i} = part("needles.part", inner_radius: 8 mm, start: 53 mm, length: 11.4 mm)
  use needles_{i} = part("needles.part")
  joint planet_{i}_turn = revolute(carrier.pin_{i}, planet_{i}.base, same_way: true, follows: rotor_turn, ratio: -54 / 13 / 8.2, at: {(-120*i*54/13)%360-360*(i>0):.6f} deg)
  joint j_outer_needles_{i} = fixed(carrier.pin_{i}, outer_needles_{i}.base, same_way: true)
  joint j_needles_{i} = fixed(carrier.pin_{i}, needles_{i}.base, same_way: true)''' for i in range(3))
W('unit.asm.txt',f'''assembly "One motor with its reduction gear" {{
  use ring_a = part("stator_ring.part")
  use phase_a = part("petals_a.part")
  use phase_b = part("petals_b.part")
  use phase_c = part("petals_c.part")
  use cover = part("cover.part")
  use cap = part("end_cap.part")
  use ring_gear = part("ring_gear.part")
  use terminals = part("terminals.part")
  use out_bearing_a = part("bearing_out.part")
  use main_bearing = part("bearing_main.part")
  joint j_main = fixed(ring_a.base, main_bearing.base, same_way: true)
{fx}
  use hub = part("hub.part")
  joint rotor_turn = revolute(ring_a.base, hub.base, same_way: true)
{h}
  use sun = part("sun.part")
  joint j_sun = fixed(hub.base, sun.base, same_way: true)
  use tail_bearing = part("bearing_tail.part")
  joint j_tail = fixed(hub.base, tail_bearing.base, same_way: true)
  use carrier = part("carrier_outer.part")
  // why: the ratio is 1 + 52 / 30 * 54 / 13 = 8.2
  joint output_turn = revolute(ring_a.base, carrier.base, same_way: true, follows: rotor_turn, ratio: 1 / 8.2)
  use carrier_inner = part("carrier_inner.part")
  joint j_inner = fixed(carrier.base, carrier_inner.base, same_way: true)
  use flange = part("output_flange.part")
  joint j_flange = fixed(carrier.base, flange.base, same_way: true)
{pl}
}}''')
W('main.asm.txt','''assembly "Petal motor, 1200 hp" {
  // why: two separate motors in one housing, one for each rear wheel, so there is no differential
  use wall = part("middle_wall.part")
  use left = assembly("unit.asm")
  use right = assembly("unit.asm")
  joint left_side = fixed(wall.side_a, left.ring_a.base, same_way: true)
  joint right_side = fixed(wall.side_b, right.ring_a.base, same_way: true)
}''')
