extends Node3D
var car:Node3D
var cam=Camera3D.new()
var speed:=0.0
var hud=Label.new()
var buttons=[]
var wheels=[]

func _ready():
 add_child(load("res://RadiatorSprings.glb").instantiate())
 car=load("res://Car.glb").instantiate()
 add_child(car)
 for n in car.get_children():
  if n.name.begins_with("Wheel"):wheels.append(n)
 add_child(cam)
 cam.fov=64
 var light=DirectionalLight3D.new()
 add_child(light)
 light.rotation_degrees=Vector3(-36,-58,0)
 light.shadow_enabled=true
 light.light_color=Color("ffdfb6")
 light.light_energy=1.5
 var env=Environment.new()
 env.background_mode=Environment.BG_SKY
 env.sky=Sky.new()
 env.sky.sky_material=ProceduralSkyMaterial.new()
 env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
 env.ambient_light_color=Color("ffe7d7")
 env.ambient_light_energy=.64
 env.fog_enabled=true
 env.fog_density=.0015
 cam.environment=env
 add_child(hud)
 hud.position=Vector2(26,22)
 hud.add_theme_font_size_override("font_size",27)
 hud.add_theme_color_override("font_shadow_color",Color.BLACK)
 for i in range(5):
  var btn=Button.new()
  add_child(btn)
  btn.text=["◀","▶","ТОРМОЗ","ГАЗ","ЗАНОВО"][i]
  btn.position=Vector2([24,192,924,1092,1092][i],554 if i<4 else 20)
  btn.size=Vector2(150,134 if i<4 else 65)
  btn.add_theme_font_size_override("font_size",25)
  btn.focus_mode=Control.FOCUS_NONE
  btn.modulate.a=.78
  buttons.append(btn)
 buttons[4].pressed.connect(reset)
 var atlas=TextureRect.new()
 atlas.texture=load("res://Plan.jpg")
 atlas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 atlas.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
 atlas.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
 atlas.visible=false
 var shade=ColorRect.new()
 shade.color=Color("121c26ea")
 shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
 add_child(shade)
 shade.add_child(atlas)
 shade.visible=false
 var map_btn=Button.new()
 map_btn.position=Vector2(921,20)
 map_btn.size=Vector2(150,65)
 map_btn.text="КАРТА"
 map_btn.add_theme_font_size_override("font_size",24)
 add_child(map_btn)
 map_btn.pressed.connect(func():
  shade.visible=not shade.visible
  atlas.visible=shade.visible
  map_btn.text="НАЗАД" if shade.visible else "КАРТА"
  speed=0
  touches.clear()
  set_physics_process(not shade.visible)
 )

 reset()
func reset():
 car.position=Vector3(2.8,.021,134)
 car.rotation=Vector3.ZERO
 speed=0

 camera_follow()
func camera_follow():
 cam.position=car.position+car.basis*Vector3(0,3.2,8.2)
 cam.look_at(car.position-car.basis.z*6+Vector3.UP*1.1)
func _physics_process(dt):
 if Input.is_key_pressed(KEY_R):reset()
 var left=Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT) or buttons[0].button_pressed or touches.values().has(0)
 var right=Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT) or buttons[1].button_pressed or touches.values().has(1)
 var gas=Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP) or buttons[3].button_pressed or touches.values().has(3)
 var brake=Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN) or buttons[2].button_pressed or touches.values().has(2)
 speed=move_toward(speed,-7 if brake else (28 if gas else 0),dt*(18 if brake else (9 if gas else 4)))
 car.rotate_y((int(left)-int(right))*clampf(speed*.18,-1.35,1.35)*dt)
 var old=car.position
 car.position-=car.basis.z*speed*dt
 var p=car.position
 var free=absf(p.x)<5.35 and p.z>=-82 and p.z<=218
 free=free or (absf(p.z)<3.9 and absf(p.x)<184)
 free=free or (absf(p.z+96)<4.2 and absf(p.x)<184)
 free=free or (p.z<=-81 and p.z>=-100 and absf(p.x)<24)
 if not free or Vector2(p.x,p.z+91).length()<7.3:
  car.position=old
  speed=0
 car.position.y=.032 if p.z < -80 else .017
 for w in wheels:w.rotate_x(-speed*dt/.438)
 var area="ГЛАВНАЯ УЛИЦА"
 if car.position.z < -80:area="ПЛОЩАДЬ СУДА"
 if car.position.z>117:area="ВЪЕЗД  •  ROUTE 66"
 elif car.position.z>82:area="МЭТР   /   ФИЛЛМОР"
 elif car.position.z>52:area="МОТЕЛЬ   /   СЕРЖАНТ"
 elif car.position.z>32:area="КЛИНИКА ДОКА"
 elif car.position.z>5:area="ЛИЗЗИ   /   ФЛО"
 elif car.position.z>-5:area="ПЕРЕКРЁСТОК"
 elif car.position.z>-48:area="ЛУИДЖИ   /   РАМОН"
 if absf(car.position.x)>26:area="ДОЛИНА"
 hud.text="%s    %d км/ч" % [area,abs(speed)*3.6]
 camera_follow()
var touches={}
func _input(e):
 if e is InputEventScreenTouch or e is InputEventScreenDrag:
  touches.erase(e.index)
  if e is InputEventScreenTouch and not e.pressed:return
  for i in range(4):
   if buttons[i].get_global_rect().has_point(e.position):touches[e.index]=i
