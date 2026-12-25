extends SceneTree
func _init():
	var t=1798200000.0+9*3600; var res=[]
	for sd in 8:
		var d=load("res://director/director.gd").new(); d.setup({"slug":"miami","world_dir":"","seed":sd+1,"civil_unix":t})
		for i in 900*(sd+1): d.step(0.1,{"civil_unix":t+i*0.1})
		var tt=t+90*(sd+1); var w=d.route_ahead(130.0,130.0); var w2=d.route_ahead(133.0,133.0); var haz={"id":"h","x":w[0],"z":w[2],"yaw":atan2(-(w2[0]-w[0]),-(w2[2]-w[2])),"speed":0.0,"length":4.7,"width":1.9,"hazard":true}
		var mind=1e9; var minv=99.0; var maxb=0.0; var passed=-1.0; var hit=false; var S=d.core.sim
		for i in 900:
			tt+=0.1; d.guests([haz] if i<600 else []); d.step(0.1,{"civil_unix":tt}); var e=d.ego()
			var hb=[Vector2(haz.x,haz.z),Vector2(-sin(haz.yaw),-cos(haz.yaw)),e.y]; var eb=S._box(0,S.odo[0])
			if i<600 and S._meet(eb,S.ln[0],S.wd[0],hb,4.7,1.9): hit=true
			mind=min(mind,Vector2(e.x-haz.x,e.z-haz.z).length()); minv=min(minv,e.speed); maxb=max(maxb,-e.accel)
			if passed<0 and (Vector2(e.x,e.z)-hb[0]).dot(hb[1])>6.0 and mind<12: passed=i*0.1
		var g=d.core.graph; res.append([sd,"nearest m",snappedf(mind,.1),"slowest",snappedf(minv,.1),"brake",snappedf(maxb,.1),"passed after s",passed,"touched",hit,"lanes",g.edge_lanes[g.edge_of(S.lane_of(0))],"why",S.lc_dir[0]])
	for r in res: print(r)
	quit()
