"""Arrange this project in millimetres. The studio supplies the Blender primitives."""
PART = ROOT / "parts" / "oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth"


def arrange(**kwargs):
    bench(106,-6)
    tools(106,-6)
    cache=ROOT/"build/showcase"
    mesh(PART/"3dpr.stl")
    mesh(cache/"model_3d_body.stl","black",(0,-14.28,2.47))
    mesh(cache/"model_3d_pins.stl","brass",(0,-14.28,2.47))
    mesh(cache/"housing.stl","black",(1.27,-13.01,1.22))
    for i,c in enumerate(("red","white","blue")):
        k=i-1
        x=1.27+2.54*k
        mid=1.27+1.45*k
        a=1.27+2.6*k
        cable("Lead",c,[(x,.8,2.47),(x,2.15,2.47),(mid,4.5,2.15),(mid,7,.4),(mid,8.4,-2.9),(mid,11.7,-4),(a,24,-4.5),(a,32,0),(a+50,65+3*k,0)],.46)
    camera(98,(0,-1,1),(.58,-1.2,1.47))
