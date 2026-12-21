extends SceneTree
func _init():call_deferred("test")
func test():
 var g=load("res://Drive.tscn").instantiate()
 root.add_child(g)
 g.set_physics_process(false)
 g.touches={0:3}
 for i in range(780):g._physics_process(1.0/60)
 print("stop ",g.car.position)
 assert(g.car.position.z < -82 and g.car.position.z > -85)
 for z in [0,-96]:
  for s in [-1,1]:
   g.car.position=Vector3(s*9,.03,z)
   g.car.rotation.y=-s*PI/2
   g.speed=0
   for i in range(280):g._physics_process(1.0/60)
   print("exit ",g.car.position)
   assert(g.car.position.x*s>80)
 for s in [-1,1]:
  g.reset()
  g.car.position=Vector3(0,.02,6)
  g.touches={0:1 if s==1 else 0}
  for i in range(70):
   g.speed=8.1
   g._physics_process(1.0/60)
   assert(g.speed>0)
  g.touches={0:3}
  for i in range(120):g._physics_process(1.0/60)
  print("turned ",g.car.position)
  assert(g.car.position.x*s>28)
 for child in g.get_children():
  if child is Button and child.text=="КАРТА":
   child.pressed.emit()
   assert(child.text=="НАЗАД")
   child.pressed.emit()
   assert(child.text=="КАРТА")
   print("Map toggle OK")
 print("PASS")
 quit()
