"""Original cartoon cars: `blender -b -t 2 -P generate_cars.py -- /path/to/assets`.
No external assets. Input in engine coordinates: X width, Y up, forward -Z.
"""
import bpy,bmesh, math, sys, os, random
from mathutils import Vector
from math import sin,cos,pi,sqrt,tau
OUT=os.path.abspath(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else os.path.dirname(__file__)
os.makedirs(OUT,exist_ok=True)
def scene():
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 for x in list(bpy.data.materials): bpy.data.materials.remove(x)
def BL(v):return (v[0],-v[2],v[1])
def cv(v):return Vector(v)
def hex(s):
 c=[int(s.removeprefix('#')[i:i+2],16)/255 for i in (0,2,4)]
 return [(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x in c]+[1.]
def mat(name,s,rough=.52,metal=0.):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=hex(s)
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 return m
def setm(o,m):
 if m:o.data.materials.append(m)
 return o
def mesh(name,verts,faces,m,smooth=False):
 d=bpy.data.meshes.new(name);d.from_pydata([BL(v) for v in verts],[],faces);d.update()
 bm=bmesh.new();bm.from_mesh(d);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(d);bm.free()
 o=bpy.data.objects.new(name,d);bpy.context.collection.objects.link(o)
 for f in d.polygons:f.use_smooth=smooth
 return setm(o,m)
def activate(o):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o

def bevel(o,r=.04,n=3):
 if r<=0:return o
 b=o.modifiers.new('Soft formed edges','BEVEL');b.width=r;b.segments=n
 b.affect='EDGES'
 b.limit_method='ANGLE';b.angle_limit=.33
 activate(o);bpy.ops.object.modifier_apply(modifier=b.name)
 for p in o.data.polygons:
  if len(p.vertices)<5:p.use_smooth=True
 nrm=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');nrm.keep_sharp=True
 bpy.ops.object.modifier_apply(modifier=nrm.name)
 return o

def cube(name,p,d,m,r=.028):
 bpy.ops.mesh.primitive_cube_add(size=1,location=BL(p));o=bpy.context.object;o.name=name;o.scale=(d[0],d[2],d[1]);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);setm(o,m);return bevel(o,r)

def ell(name,p,d,m,n=24,rings=12):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=n,ring_count=rings,radius=1,location=BL(p));o=bpy.context.object;o.name=name;o.scale=(d[0]*.5,d[2]*.5,d[1]*.5)
 for f in o.data.polygons:f.use_smooth=True
 return setm(o,m)

def tube(name,a,b,r,m,n=12,r2=None):
 a0=Vector(BL(a));b0=Vector(BL(b));d=b0-a0
 if d.length<.0005:return
 if r2 is None:r2=r
 bpy.ops.mesh.primitive_cone_add(vertices=n,radius1=r,radius2=r2,depth=d.length,location=(a0+b0)*.5)
 o=bpy.context.object;o.name=name;o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
 for f in o.data.polygons:f.use_smooth=len(f.vertices)==4
 return setm(o,m)

def chain_tube(name,points,r,m,n=8):
 verts=[];faces=[]
 p=[Vector(x) for x in points];last=None
 for i in range(len(p)):
  d=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
  q=d.cross(Vector((0,0,1)))
  if q.length<.01:q=d.cross(Vector((1,0,0)))
  q.normalize()
  if last is not None and last.dot(q)<0:q=-q
  last=q;rr=d.cross(q).normalized()
  verts += [tuple(p[i]+r*(q*cos(s*tau/n)+rr*sin(s*tau/n))) for s in range(n)]
  if i:
   for s in range(n):j=(s+1)%n;faces.append(((i-1)*n+s,(i-1)*n+j,i*n+j,i*n+s))
 faces.extend([tuple(range(n-1,-1,-1)),tuple(n*(len(p)-1)+v for v in range(n))]);return mesh(name,verts,faces,m,True)

def ring(name,p,major,minor,m,seg=36,sides=8,axis='X'):
 v=[];face=[]
 for i in range(seg):
  a=tau*i/seg
  for j in range(sides):
   b=tau*j/sides;R=major+minor*cos(b);local=(minor*sin(b),R*cos(a),R*sin(a)) if axis=='X' else (R*cos(a),R*sin(a),minor*sin(b));v.append(tuple(p[k]+local[k] for k in range(3)))
 for i in range(seg):
  for j in range(sides):
   k=(i+1)%seg;l=(j+1)%sides;face.append((i*sides+j,k*sides+j,k*sides+l,i*sides+l))
 return mesh(name,v,face,m,True)

def sheet(name,pts,m,thick=.009):
 v=[tuple(p) for p in pts]+[(p[0],p[1],p[2]+thick) for p in pts]
 n=len(pts);fs=[tuple(range(n)),tuple(range(n,2*n))[::-1]]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
 return mesh(name,v,fs,m)

def slice_body(name,keys,m,ring_size=14):
 # keys are longitudinal z, half width, bottom, top. Outline is a rounded waist.
 # Coordinates sampled from hand-drawn front/side sections, no source model.
 controls=[(-.70,0),(.70,0),(.89,.08),(1,.26),(1,.56),(.99,.75),(.90,.90),(.72,.975),(.44,1),(-.44,1),(-.72,.975),(-.90,.90),(-.99,.75),(-1,.56),(-1,.26),(-.89,.08)]
 vv=[];fs=[]
 for z,w,b,t in keys:
  vv += [(xx*w,b+(t-b)*yy,z) for xx,yy in controls]
 n=len(controls)
 for j in range(len(keys)-1):
  for i in range(n):q=(i+1)%n;fs.append((j*n+i,j*n+q,(j+1)*n+q,(j+1)*n+i))
 fs.extend([tuple(range(n-1,-1,-1)),tuple(n*(len(keys)-1)+x for x in range(n))]);return mesh(name,vv,fs,m,True)

def pivot(name,p):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.empty_display_size=.13;o.location=BL(p);return o

def parent_keep(o,p):
 bpy.context.view_layer.update();W=o.matrix_world.copy();o.parent=p;o.matrix_parent_inverse=p.matrix_world.inverted();o.matrix_world=W

def join(name,objects):
 objects=[o for o in objects if o and o.type=='MESH']
 if not objects:return None
 W=objects[0].matrix_world.copy();activate(objects[0]);
 for o in objects[1:]:o.select_set(True)
 bpy.ops.object.join();o=bpy.context.object;o.name=name;return o

def part_group(name,fn):
 before=set(bpy.data.objects);fn();return join(name,[o for o in bpy.data.objects if o not in before])

def patch_on_side(name,x0,pts,m,sgn=1,offset=.003):
 return mesh(name,[(sgn*(x0+offset),y,z) for y,z in pts],[tuple(range(len(pts)))],m)

# Four named wheel pivot nodes; animated by rotating local X. Each wheel
# is consolidated into one mesh child, with multiple material sections.
def wheel(key,p,sgn,r,w,theme):
 o=pivot(key,p);start=set(bpy.data.objects);pr=theme['tire'];side=theme['side'];inner=theme['hub'];al=theme['metal'];bolt=theme['bolt']
 x,y,z=p
 # Continuous tyre, slightly raised sidewall, visible rim lip and wear seam.
 tube('Tyre_core',(x-w*.46,y,z),(x+w*.46,y,z),r*.947,pr,44)
 for k in [-1,1]:
  xx=x+k*w*.37
  ring('Rounded_tyre_shoulder',(xx,y,z),r*.866,r*.137,side,44,10)
  ring('Tyre_sidewall_finish',(x+k*(w*.39+r*.05),y,z),r*.777,r*.011,pr,40,5)
 f=x+sgn*(w*.49+.012)
 tube('Rim_barrel',(x-sgn*w*.44,y,z),(f,y,z),r*.678,inner,38)
 ring('Machined_rim_lip',(f+sgn*.004,y,z),r*.672,r*.042,al,38,7)
 tube('Rim_recess',(f-sgn*.009,y,z),(f+sgn*.003,y,z),r*.556,bolt,30)
 for i in range(6):
  a=i*tau/6.;a0=(f+sgn*.018,y+cos(a)*r*.154,z+sin(a)*r*.154);b0=(f+sgn*.016,y+cos(a+.12)*r*.594,z+sin(a+.12)*r*.594)
  tube('Sculpted_spoke',a0,b0,r*(.105 if theme['race'] else .112),inner,6,r*.066)
 tube('Center_hub',(f,y,z),(f+sgn*.044,y,z),r*.247,inner,20)
 tube('Center_cap',(f+sgn*.044,y,z),(f+sgn*.051,y,z),r*.131,al,16)
 for j in range(5):
  a=j*tau/5.;q=(f+sgn*.047,y+cos(a)*r*.181,z+sin(a)*r*.181)
  tube('Stud',q,(q[0]+sgn*.017,q[1],q[2]),r*.036,al,6)
 shell=join(key+'_Geometry',[a for a in bpy.data.objects if a not in start]);activate(shell);bpy.context.scene.cursor.location=BL(p);bpy.ops.object.origin_set(type='ORIGIN_CURSOR',center='MEDIAN');parent_keep(shell,o);bpy.context.scene.cursor.location=(0,0,0)
 return o

def face_racer(m):
 # Sloping windshield face. z follows y, two eye whites hugging the face, no decals.
 def F(x,y,p=0.):return (x,y,-1.174+(y-1.0)*.94+p)
 surround=[(-.796,1.015),(-.74,1.175),(-.56,1.416),(-.41,1.446),(.41,1.446),(.56,1.416),(.74,1.175),(.796,1.015),(.62,.982),(-.62,.982)]
 sheet('Windshield_graphite_seal',[F(x,y,.031) for x,y in surround],m['seal'])
 glass=[(-.758,1.034),(-.718,1.179),(-.525,1.406),(-.38,1.417),(.38,1.417),(.525,1.406),(.718,1.18),(.758,1.034),(.57,1.008),(-.57,1.008)]
 sheet('Midnight_glazing',[F(x,y,.016) for x,y in glass],m['glass'])
 for side in (-1,1):
  eye=[(.046,1.062),(.071,1.211),(.133,1.330),(.272,1.36),(.447,1.346),(.544,1.279),(.635,1.153),(.613,1.079),(.437,1.034),(.202,1.033)]
  pts=[F(x*side,y,-.008) for x,y in eye];sheet('Warm_ivory_expression',[*pts],m['white'])
  cx=.288*side-.025;cy=1.177+(0.005 if side==1 else 0)
  for name,xx,yy,rx,ry,zoff,mm in [('Iris_outer',cx,cy,.114,.125,-.028,m['darkiris']),('Iris_blue',cx,cy,.094,.111,-.032,m['iris']),('Pupil',cx+.006,cy+.006,.057,.085,-.037,m['ink']),('Eye_light',cx-.024,cy+.050,.032,.030,-.043,m['white']),('Pin_glint',cx+.024,cy-.025,.013,.012,-.045,m['ice'])]:
   sheet(name,[F(xx+rx*cos(t*tau/30),yy+ry*sin(t*tau/30),zoff) for t in range(30)],mm,.002)
  brow=[F(a*side,b,-.042) for a,b in [(.085,1.347),(.178,1.38),(.39,1.385),(.532,1.330)]];chain_tube('Expressive_brow',brow,.020,m['deep'],7)
 # Smile on the front fascia. White crown is its own inset surface, no intersecting shell.
 z=-2.284
 pts=[(-.612,.525),(-.55,.604),(-.407,.584),(-.17,.559),(.10,.563),(.33,.600),(.546,.675),(.637,.673),(.589,.550),(.50,.435),(.33,.371),(.08,.347),(-.17,.359),(-.37,.405),(-.52,.47)]
 def Z(x):return z+.011*(abs(x)/.64)**2
 sheet('Carved_smile_shadow',[(x,y,Z(x)) for x,y in pts],m['ink'])
 pts=[(-.535,.571),(-.396,.556),(-.155,.533),(.093,.537),(.320,.572),(.550,.628),(.505,.549),(.363,.510),(.16,.493),(-.138,.490),(-.371,.511)]
 sheet('Friendly_smile_teeth',[(x,y,Z(x)-.006) for x,y in pts],m['white'])
 pts=[(-.120,.374),(-.085,.405),(.038,.423),(.145,.414),(.206,.389),(.126,.366),(.02,.361)]
 sheet('Warm_smile_interior',[(x,y,Z(x)-.009) for x,y in pts],m['tongue'])
 for side in [-1,1]:
  pts=[(.630,.721),(.769,.757),(.880,.735),(.855,.686),(.700,.691)]
  sheet('Layered_headlamp',[(side*x,y,-2.209+.095*((x-.63)/.25)) for x,y in pts],m['ivory'])
  pts=[(.680,.719),(.767,.741),(.839,.728),(.807,.701)];sheet('Headlamp_highlight',[(side*x,y,-2.214+.095*((x-.63)/.25)) for x,y in pts],m['ice'])

def racing():
 scene();m={
 'red':mat('Firebrick gloss · race paint','#bd231c',.31,.10), 'shine':mat('Vermilion enamel','#eb3d27',.27,.07),'deep':mat('Deep warm red accent','#882019',.37,.09),
 'black':mat('Graphite trim','#30252a',.54),'ink':mat('Mouth interior','#321c20',.87),'glass':mat('Glazing navy charcoal','#35445a',.26,.12),'seal':mat('Windshield seal','#251f2b',.64),'white':mat('Ivory eyes and teeth','#fff0d9',.44),'tongue':mat('Smile inner coral','#b74e48',.65),'ivory':mat('Indicator warm ivory','#ffcd88',.34),'ice':mat('Cool glass highlight','#e5f4ed',.31),'darkiris':mat('Iris deep teal','#21434a',.55),'iris':mat('Iris lagoon teal','#52aeb2',.54),'yellow':mat('Golden yellow lightning','#ffc449',.39),'sun':mat('Lightning highlight','#ffe293',.43),'darkgold':mat('Lightning outline','#8d3021',.58),'rim':mat('Dark metallic red rim','#982b25',.38,.36),'metal':mat('Machined alloy','#b3ac9c',.35,.42),'tire':mat('Dry black rubber','#212023',.87),'side':mat('Soft tyre shoulder','#332a2b',.86), 'amber':mat('Rear red lamps','#e75f47',.35),'fender':mat('Black arch liner','#392829',.82)}
 def body():
  keys=[(-2.234,.59,.312,.635),(-2.195,.81,.285,.755),(-2.042,.957,.255,.818),(-1.78,1.019,.241,.875),(-1.46,1.03,.236,.923),(-1.18,1.036,.226,.941),(-.925,1.012,.224,.909),(-.61,.989,.210,.891),(-.20,.971,.202,.916),(.16,.971,.202,.925),(.55,.995,.209,.914),(.90,1.031,.22,.924),(1.24,1.054,.227,.961),(1.53,1.038,.251,.956),(1.80,.996,.286,.902),(2.015,.887,.319,.820),(2.089,.719,.375,.730)]
  slice_body('Sculpted_body_shell',keys,m['red']);cube('Painted_chassis', (0,.285,0),(1.66,.200,3.98),m['black'],.085)
  slice_body('Chin_splitter',[(-2.248,.618,.247,.304),(-2.19,.829,.236,.313),(-1.986,.978,.235,.31),(-1.77,.981,.253,.309)],m['black'])
  # Sculpted hood and rear haunches emphasize original waist and track width.
  slice_body('Satin_bonnet_vent_bridge',[(-1.78,.57,.820,.861),(-1.58,.65,.847,.902),(-1.16,.71,.892,.958),(-.82,.71,.893,.963)],m['shine'])
  slice_body('Fastback_cabin',[(-1.16,.746,.854,1.01),(-1.02,.739,.874,1.13),(-.83,.679,.888,1.34),(-.60,.626,.890,1.46),(-.30,.632,.898,1.519),(.16,.636,.932,1.523),(.56,.628,.916,1.476),(.94,.593,.894,1.356),(1.32,.561,.837,1.14),(1.63,.606,.826,.949)],m['red'])
  for side in [-1,1]:
   sidepts=[(.953,-.83),(1.107,-.889),(1.408,-.484),(1.468,-.161),(1.464,.347),(1.386,.662),(1.175,1.061),(1.012,1.345),(.993,.948),(.984,-.51)]
   v=[(side*(.644+(.02 if y<1.09 else 0)),y,z) for y,z in sidepts];mesh('Side_fastback_glass',v,[list(range(len(v)))],m['glass'])
   chain_tube('Side_window_lower_red_trim',[(side*.666,.983,-.84),(side*.666,.961,-.399),(side*.683,1.002,.340),(side*.704,1.021,.98)],.029,m['deep'],7)
   # Raised front/rear lips silhouette around tyre arches; lifted for visual clearance.
   for zc in [-1.25,1.31]:
    p=[(side*(.995+.031*sin(t*pi/16)),.405+.486*sin(t*pi/16),zc+.474*cos(t*pi/16)) for t in range(17)]
    chain_tube('Hand_formed_arch_lip',p,.054,m['deep'],8)
    q=[(side*(1.017+.027*sin(t*pi/14)),.432+.486*sin(t*pi/14),zc+.479*cos(t*pi/14)) for t in range(15)];chain_tube('Red_fender_edge',q,.039,m['shine'],9)
   cube('Side_rocker',(side*.989,.28,.05),(.12,.145,1.54),m['deep'],.053)
   ell('Mirror',(side*.782,1.076,-.75),(.266,.144,.23),m['shine'],16,8)
   # A lightning bolt with asymmetric points and layered enamel, no lettering.
   bolt=[(.716,-.860),(.756,-.478),(.612,-.079),(.744,.018),(.438,.961),(.550,.188),(.420,.162)]
   patch_on_side('Bolt_deep_ink',1.064,[(.58+(y-.58)*1.13,.06+(z-.06)*1.04) for y,z in bolt],m['darkgold'],side,-.003)
   patch_on_side('Gold_lightning_flank',1.064,bolt,m['yellow'],side,.004)
   patch_on_side('Gold_flash_edge',1.064,[(.715,-.776),(.739,-.477),(.598,-.077),(.697,-.002),(.568,.352),(.588,.106),(.505,.088)],m['sun'],side,.013)
   if side==1:cube('Fuel_cap',(1.025,.805,1.03),(.025,.163,.178),m['deep'],.024)
   ell('Rear_tail_lamp',(side*.691,.692,2.053),(.328,.149,.153),m['amber'],18,8)
   cube('Spoiler_stanchion',(side*.587,1.023,1.71),(.124,.282,.237),m['deep'],.047)
   tube('Exhaust_round',(side*.647,.343,1.949),(side*.647,.369,2.108),.102,m['metal'],16)
   tube('Exhaust_dark_mouth',(side*.647,.369,2.108),(side*.647,.373,2.118),.069,m['black'],16)
  slice_body('Tail_wing',[ (1.43,.83,1.101,1.200),(1.51,.999,1.133,1.234),(1.73,1.026,1.168,1.277),(1.845,.961,1.222,1.306)],m['shine'])
  cube('Rear_black_valance',(0,.324,1.992),(1.64,.142,.220),m['black'],.058)
  face_racer(m)
 part_group('Race_Body_and_Expression',body)
 for z,l in [(-1.255,'Front'),(1.31,'Rear')]:
  for side,k in [(-1,'Left'),(1,'Right')]:wheel('Wheel'+l+k,(side*.91,.416,z),side,.416,.348,{'tire':m['tire'],'side':m['side'],'hub':m['rim'],'metal':m['metal'],'bolt':m['black'],'race':True})
 export('red_lightning.glb')

def glint(p,pts,m,zsh=0.):return sheet('Antique_reflection',[(p[0]+x,p[1]+y,p[2]+zsh) for x,y in pts],m,.004)
def tow_face(m):
 def F(x,y,p=0.):return (x,y,-.818+(y-1.23)*.50+p)
 surround=[(-.818,1.235),(-.805,1.675),(-.742,1.832),(-.625,1.896),(.625,1.896),(.742,1.832),(.805,1.675),(.818,1.235),(.692,1.199),(-.692,1.199)]
 sheet('Pressed_cab_seal',[F(x,y,.032) for x,y in surround],m['seal'])
 glass=[(-.774,1.256),(-.762,1.665),(-.69,1.822),(-.60,1.862),(.60,1.862),(.69,1.822),(.762,1.665),(.774,1.256),(.661,1.224),(-.661,1.224)]
 sheet('Weathered_front_glazing',[F(x,y,.012) for x,y in glass],m['glass'])
 for sd in [-1,1]:
  x,y=(sd*.334-.020,1.549+(.015 if sd==1 else 0))
  eye=[(.043,1.282),(.041,1.536),(.079,1.711),(.182,1.779),(.388,1.798),(.543,1.759),(.656,1.645),(.695,1.467),(.642,1.318),(.564,1.273),(.395,1.250),(.195,1.252)]
  sheet('Friendly_windscreen_eye',[F(s*sd,t,-.009) for s,t in eye],m['white'])
  for name,xx,yy,rx,ry,zoff,mm in [('Iris_outer',x,y,.136,.160,-.024,m['darkiris']),('Iris_honey',x,y,.113,.139,-.030,m['iris']),('Warm_pupil',x+.002,y+.012,.063,.095,-.036,m['ink']),('Eye_light',x-.028,y+.070,.037,.036,-.042,m['white']),('Pin_glint',x+.029,y-.027,.013,.012,-.043,m['ice'])]:
   sheet(name,[F(xx+rx*cos(t*tau/32),yy+ry*sin(t*tau/32),zoff) for t in range(32)],mm,.002)
  brow=[F(a*sd,b,-.042) for a,b in [(.09,1.766),(.226,1.810),(.457,1.817),(.623,1.746)]];chain_tube('Worn_brow',brow,.022,m['deep'],7)
 box=(-.46,.0,-2.14)
 pts=[(-.539,.510),(-.461,.557),(-.280,.505),(-.078,.466),(.161,.473),(.371,.526),(.524,.580),(.591,.529),(.540,.448),(.381,.369),(.190,.343),(-.012,.351),(-.253,.386),(-.448,.421)]
 def Z(x):return -2.200+abs(x)*.022
 sheet('Tow_truck_smile_shadow',[(x,y+.055,Z(x)) for x,y in pts],m['ink'])
 pts=[(-.305,.505),(-.111,.465),(.043,.458),(.04,.376),(-.126,.367),(-.276,.407)]
 sheet('First_gap_tooth',[(x,y+.055,Z(x)-.006) for x,y in pts],m['white'])
 pts=[(.139,.464),(.276,.501),(.319,.511),(.326,.404),(.226,.379),(.135,.372)]
 sheet('Second_gap_tooth',[(x,y+.055,Z(x)-.010) for x,y in pts],m['white'])
 for sd in [-1,1]:
  p=(sd*.727,.817,-1.92);tube('Black_lamp_socket',p,(p[0],p[1],-2.125),.188,m['deep'],22)
  q=(p[0],p[1],-2.130);ring('Weathered_lamp_ring',q,.149,.030,m['metal'],28,8,'Z')
  if sd==-1:
   ell('Gold_sealed_headlight',(q[0],q[1],-2.165),(.263,.267,.099),m['cream'],20,10)
   glint((q[0],q[1],-2.215),[(-.075,.054),(-.039,.094),(-.012,.085),(-.054,.031)],m['white'])
  else:
   tube('Missing_lamp_dark_recess',p,(p[0],p[1],-2.144),.129,m['seal'],20)
   ell('Small_blue_reflector',(p[0]-.028,p[1]+.017,-2.157),(.079,.076,.033),m['ice'],12,6)

def rust_patch(name,face,p,lits,sg,m,seed):
 # Local geometric paint flake. Wavy outline nested tones, no image texture.
 rng=random.Random(seed)
 for i in range(3):
  factor=(1.,.79,.52)[i];value=(m['rust'],m['rust2'],m['rust3'])[i]
  verts=[]
  for j in range(11):
   a=tau*j/11.;r=.76+.24*rng.random();u=cos(a)*lits[0]*factor*r;v=sin(a)*lits[1]*factor*r
   if face=='x':verts.append((p[0]+sg*.0014*i,p[1]+v,p[2]+u))
   elif face=='y':verts.append((p[0]+v,p[1]+sg*.0014*i,p[2]+u))
   else:verts.append((p[0]+u,p[1]+v,p[2]+sg*.0014*i))
  mesh(name,verts,[tuple(range(len(verts)))],value)

def tow():
 scene();m={
 'paint':mat('Faded lagoon teal','#487b76',.73), 'light':mat('Salty seafoam panels','#68a099',.71),'dark':mat('Old blue-green steel','#3f6058',.72),'deep':mat('Oxidized steel frame','#475949',.74),
 'glass':mat('Old gray glass','#4a6264',.36,.06),'seal':mat('Old rubber window seal','#363c38',.85),'ink':mat('Warm recess shadow','#302923',.9), 'white':mat('Parchment ivory eyes','#fff3d4',.45),'ice':mat('Bright milk-blue glass','#d8e6d4',.48),
 'darkiris':mat('Deep amber iris outline','#635137',.65),'iris':mat('Honey hazel eyes','#ac8649',.61),'cream':mat('Faded brass / lamp glass','#e9bb78',.49,.12),'bronze':mat('Worn tow assembly ochre','#9c744b',.72),
 'rust':mat('Rust warm shadow','#614137',.91),'rust2':mat('Rust burnt orange','#9e5236',.89),'rust3':mat('Rust powder','#bf7a4c',.94),'metal':mat('Dull brushed aluminium','#9b9a85',.61,.37),
 'rims':mat('Center painted teal wheel hubs','#52706b',.65,.24),'tire':mat('Utility tyre rubber','#2c2927',.91),'shoulder':mat('Oxidized tyre shoulders','#383330',.89),'redlamp':mat('Orange service reflectors','#c25c3b',.52),'wood':mat('Weather-browned timber','#91664b',.82),'wood2':mat('Dry ash plank','#ad8461',.79),'cable':mat('Old rope / cable dark beige','#6a5a46',.87)}
 def body():
  slice_body('Old_truck_frame',[(-2.12,.747,.280,.511),(-1.86,.990,.306,.580),(-1.35,1.025,.338,.658),(-.50,1.034,.336,.693),(.30,1.034,.338,.721),(1.2,1.041,.337,.720),(2.18,1.012,.338,.684),(2.51,.845,.370,.628)],m['deep'])
  # Chunky pressure-formed front end and crusty cab aft of the short bonnet.
  slice_body('Bulbous_bonnet',[(-2.12,.611,.555,.861),(-2.051,.767,.583,1.002),(-1.846,.868,.585,1.148),(-1.598,.889,.588,1.240),(-1.322,.831,.578,1.294),(-1.052,.749,.594,1.281),(-.69,.784,.602,1.239),(-.545,.828,.601,1.235)],m['paint'])
  slice_body('Cab_profile',[(-.78,.759,.651,1.187),(-.699,.838,.620,1.398),(-.579,.859,.632,1.707),(-.415,.859,.642,1.923),(-.222,.853,.652,2.073),(.055,.859,.648,2.118),(.417,.858,.647,2.114),(.704,.844,.652,2.016),(.883,.819,.658,1.852),(.959,.781,.646,1.144)],m['paint'])
  slice_body('Weathered_cab_roof',[(-.45,.766,1.883,1.976),(-.343,.815,1.944,2.058),(-.12,.847,1.998,2.123),(.24,.854,2.007,2.145),(.543,.848,1.999,2.128),(.735,.819,1.929,2.045)],m['light'])
  # Mismatched bonnet panel in contrasting washed-out paint, a real embossed break.
  for sd in [-1,1]:
   chain_tube('Stamped_hood_seam',[(sd*.529,1.166,-1.856),(sd*.622,1.24,-1.592),(sd*.619,1.284,-1.323),(sd*.55,1.285,-1.06),(sd*.52,1.265,-.783)],.017,m['dark'],7)
   sideglass=[(1.235,-.493),(1.752,-.443),(1.889,-.277),(1.895,.467),(1.785,.657),(1.302,.684),(1.236,.539)]
   patch_on_side('Cab_side_rubber_outline',.855,[(1.55+(y-1.55)*1.074,.095+(z-.095)*1.056) for y,z in sideglass],m['seal'],sd,.010)
   patch_on_side('Cab_side_antique_glazing',.855,sideglass,m['glass'],sd,.017)
   patch_on_side('No_lettering_door_panel',.855,[(.763,-.495),(1.183,-.52),(1.191,.527),(.768,.614)],m['light'] if sd==-1 else m['paint'],sd,.020)
   cube('Machined_door_pull',(sd*.899,1.162,.390),(.037,.049,.218),m['metal'],.016)
   ell('Truck_bowler_mirror',(sd*1.038,1.417,-.554),(.314,.162,.220),m['dark'],16,8)
   tube('Mirror_arm',(sd*.851,1.313,-.476),(sd*1.048,1.405,-.548),.033,m['metal'],8)
   chain_tube('Cheek_fender_lip',[(sd*(1.015+.044*sin(t*pi/16)),.480+.499*sin(t*pi/16),-1.375+.55*cos(t*pi/16)) for t in range(17)],.080,m['light'] if sd==1 else m['paint'],9)
   chain_tube('Back_fender_lip',[(sd*(1.039+.046*sin(t*pi/16)),.473+.499*sin(t*pi/16),1.705+.545*cos(t*pi/16)) for t in range(17)],.079,m['dark'],8)
   cube('Boarding_step',(sd*.982,.396,.27),(.29,.13,1.014),m['rust'],.046)
   for j in range(4):cube('Step_traction',(sd*1.012,.469,.056+j*.137),(.14,.015,.037),m['metal'],.006)
   cube('Rear_side_rail',(sd*.969,.82,1.746),(.192,.34,1.386),m['dark'],.055)
   for j in range(4):
    z=1.19+j*.338;cube('Rear_side_rail_fittings',(sd*1.064,.878,z),(.042,.153,.083),m['metal'],.013)
   cube('Tow_rear_reflector',(sd*.808,.647,2.512),(.214,.142,.065),m['redlamp'],.025)
   for j,(yy,zz,ww,hh) in enumerate([(.918,-.04,.21,.115),(.773,.40,.22,.094),(1.042,.361,.12,.064)]):
    rust_patch('Door_edge_oxidation','x',(sd*.879,yy,zz),(ww,hh),sd,m,j+(13 if sd==1 else 0))
   for j,(yy,zz,ww,hh) in enumerate([(.766,1.216,.201,.105),(.916,1.941,.191,.083),(.829,2.21,.129,.110)]):
    rust_patch('Bed_oxide','x',(sd*1.069,yy,zz),(ww,hh),sd,m,49+j)
  # Weathered plate above the grin, with a round front brake-light and uneven bumper caps.
  cube('Rounded_tow_front_fascia',(0,.530,-2.021),(1.494,.327,.218),m['paint'],.075)
  cube('Low_face_bumper',(0,.323,-2.051),(1.832,.171,.29),m['rust'],.080)
  for side in [-1,1]:cube('Bent_bumper_shoe',(side*.736,.354,-2.16),(.222,.162,.061),m['metal' if side==-1 else 'rust2'],.039)
  for i in range(5):
   z=-1.342-.092*i;tube('Bonnet_vent',(-.186,1.228+i*.003,z),(.199,1.229+i*.003,z),.015,m['deep'],8)
  for j,(xx,zz,ww,hh) in enumerate([(-.376,-1.335,.196,.112),(.261,-1.490,.181,.126),(-.122,.182,.266,.147),(.419,.440,.152,.076)]):
   rust_patch('Pitted_horizontal_paint','y',(xx,1.29 if zz<0 else 2.146,zz),(ww,hh),1,m,88+j)
  # Truck bed, triangulated boom, single pulley and curved metallic hook at the rear.
  for i in range(7):
   x=(i-3)*.255;cube('Split_tow_flatbed',(x,.762,1.725),(.242,.110,1.545),m['wood2'] if i%3==0 else m['wood'],.018)
  cube('Winch_base',(0,.866,1.177),(.923,.253,.401),m['dark'],.058)
  for sd in [-1,1]:
   pier=(sd*.484,.89,1.17);post=(sd*.327,2.627,1.59);tip=(sd*.150,2.170,2.921)
   tube('Triangulated_tow_mast',pier,post,.089,m['bronze'],8)
   tube('Long_angle_boom',post,tip,.074,m['rust'],8)
   tube('Boom_lower_reinforcement',(sd*.48,.968,1.982),post,.068,m['metal'],8)
   tube('Short_gusset',(sd*.329,2.249,1.501),(sd*.181,2.089,2.744),.052,m['bronze'],8)
   q=(sd*.461,1.089,1.283);tube('Mast_gusset_bolt',(q[0],q[1],q[2]-.01),(q[0],q[1],q[2]-.082),.058,m['metal'],10)
  for y,z in [(1.386,1.292),(1.917,1.407),(2.48,1.55),(2.17,2.905)]:tube('Boom_crossbrace',(-.327,y,z),(.327,y,z),.057,m['bronze'],8)
  tube('Winch_barrel',(-.31,1.075,1.152),(.31,1.075,1.152),.207,m['rust'],18)
  for j in range(9):ring('Coiled_rope',((j-4)*.060,1.075,1.152),.201,.016,m['cable'],18,5)
  tube('Hoist_pulley',(-.172,2.151,2.945),(.172,2.151,2.945),.142,m['metal'],17)
  chain_tube('Run_of_tow_cable',[(0,1.200,1.238),(.035,2.614,1.613),(0,2.302,2.929),(0,2.125,3.051),(0,1.477,3.047)],.022,m['cable'],8)
  tube('Hook_shackle',(0,1.452,3.047),(0,1.609,3.049),.074,m['metal'],12)
  chain_tube('Curved_sculptural_hook',[(0,1.48,3.052),(0,1.390,3.048),(0,1.244,3.055),(0,1.166,3.133),(0,1.15,3.218),(0,1.218,3.300),(0,1.307,3.29),(0,1.33,3.236)],.058,m['bronze'],10)
  cube('Steel_rear_crossmember',(0,.409,2.433),(1.541,.182,.319),m['dark'],.054)
  # Two tiny amber bumps on the cab roof, one unpainted strip.
  cube('Low_service_lamp_base',(0,2.107,.344),(.693,.081,.208),m['rust'],.033)
  for sd in [-1,1]:ell('Amber_marker',(sd*.224,2.181,.344),(.196,.151,.180),m['cream'],16,8)
  tow_face(m)
 part_group('Tow_Body_Exterior_Expression_and_Boom',body)
 for z,l in [(-1.365,'Front'),(1.709,'Rear')]:
  for sd,k in [(-1,'Left'),(1,'Right')]:wheel('Wheel'+l+k,(sd*.943,.478,z),sd,.478,.331,{'tire':m['tire'],'side':m['shoulder'],'hub':m['rims'],'metal':m['metal'],'bolt':m['deep'],'race':False})
 export('old_turquoise_tow.glb')

def export(file_name):
 path=os.path.join(OUT,file_name)
 bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',export_apply=True,export_yup=True,export_animations=False,export_cameras=False,export_lights=False,export_extras=False,export_materials='EXPORT',export_image_format='NONE')
 print('CAR_ASSET',path,os.path.getsize(path),flush=True)

if __name__=='__main__':
 racing();tow()
