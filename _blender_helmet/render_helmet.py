# Blender (5.x) turntable of タイガ's helmet. usage:
# blender -b -P render_helmet.py -- <name orange|blue> <outdir ABSOLUTE> <size> <samples> <frames> [cpu] [webp] [first last]
import bpy, sys, os, json, base64, math, array
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]
name,out,size,spp,nf=a[0],a[1],int(a[2]),int(a[3]),int(a[4])
cpu='cpu' in a[5:]
rng=[int(x) for x in a[5:] if x.isdigit()]
first,last=(rng[0],rng[1]) if len(rng)==2 else (0,nf-1)
here=os.path.dirname(os.path.abspath(__file__))
os.makedirs(out,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
# ---------- mesh from the radial grid (same data as the web version)
m=json.load(open(os.path.join(here,'geo_%s.json'%name)))
raw=base64.b64decode(m['q']); q=array.array('H'); q.frombytes(raw)
NT,NP=m['nt'],m['np']; W=NT+1; k=(m['hi']-m['lo'])/65535; c=m['c']
verts=[];uvs=[]
for i in range(NP+1):
    ph=math.pi*i/NP; sp,cp=math.sin(ph),math.cos(ph)
    for j in range(NT+1):
        th=2*math.pi*j/NT; r=m['lo']+q[i*W+j]*k
        x,y,z=c[0]+cp*r, c[1]+sp*math.cos(th)*r, c[2]+sp*math.sin(th)*r
        verts.append((x,-z,y))   # three(Y up, Z front) -> blender(Z up, -Y front)
faces=[];fuv=[]
for i in range(NP):
    for j in range(NT):
        a_=i*W+j; b_=a_+W
        faces.append((a_,b_,b_+1,a_+1))
        fuv.append(((j/NT,1-i/NP),(j/NT,1-(i+1)/NP),((j+1)/NT,1-(i+1)/NP),((j+1)/NT,1-i/NP)))
me=bpy.data.meshes.new('helmet'); me.from_pydata(verts,[],faces); me.update()
me.merge_vertices if False else None
uvl=me.uv_layers.new(name='UV')
for p,f in zip(me.polygons,fuv):
    for li,uv in zip(p.loop_indices,f): uvl.data[li].uv=uv
ob=bpy.data.objects.new('helmet',me); sc.collection.objects.link(ob)
# weld seam/poles for smooth shading (keeps UVs)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5)
bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.shade_smooth()
sd=ob.modifiers.new('sub','SUBSURF'); sd.levels=1; sd.render_levels=2
# centre on origin
bb=[ob.matrix_world@Vector(v) for v in ob.bound_box]; cen=sum(bb,Vector())/8
for v in me.vertices: v.co-=cen
piv=bpy.data.objects.new('pivot',None); sc.collection.objects.link(piv); ob.parent=piv
# ---------- material: painted shell + clear coat
mat=bpy.data.materials.new('paint'); mat.use_nodes=True; nt=mat.node_tree
bs=nt.nodes['Principled BSDF']
tx=nt.nodes.new('ShaderNodeTexImage'); tx.image=bpy.data.images.load(os.path.join(here,'tex_%s.jpg'%name)); tx.interpolation='Cubic'
nt.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
bs.inputs['Roughness'].default_value=.42
bs.inputs['Coat Weight'].default_value=1.0
bs.inputs['Coat Roughness'].default_value=.035
bs.inputs['Coat IOR'].default_value=1.5
# smoked, mirror-like visor where visor_<name>.png is white
vp=os.path.join(here,'visor_%s.png'%name)
if os.path.exists(vp):
    vx=nt.nodes.new('ShaderNodeTexImage'); vx.image=bpy.data.images.load(vp); vx.image.colorspace_settings.name='Non-Color'
    vb=nt.nodes.new('ShaderNodeBsdfPrincipled')
    dk=nt.nodes.new('ShaderNodeMixRGB'); dk.blend_type='MULTIPLY'; dk.inputs['Fac'].default_value=1; dk.inputs['Color2'].default_value=(.18,.18,.2,1)
    nt.links.new(tx.outputs['Color'],dk.inputs['Color1']); nt.links.new(dk.outputs['Color'],vb.inputs['Base Color'])
    vb.inputs['Roughness'].default_value=.02; vb.inputs['Metallic'].default_value=.35
    mx=nt.nodes.new('ShaderNodeMixShader'); mo=nt.nodes['Material Output']
    nt.links.new(vx.outputs['Color'],mx.inputs['Fac']); nt.links.new(bs.outputs['BSDF'],mx.inputs[1]); nt.links.new(vb.outputs['BSDF'],mx.inputs[2])
    nt.links.new(mx.outputs['Shader'],mo.inputs['Surface'])
me.materials.append(mat)
# ---------- world: Blender's bundled studio HDRI for reflections, transparent background
wd=bpy.data.worlds.new('w'); sc.world=wd; wd.use_nodes=True; wn=wd.node_tree
env=wn.nodes.new('ShaderNodeTexEnvironment')
sl=bpy.utils.system_resource('DATAFILES',path='studiolights/world')
cand=[f for f in os.listdir(sl) if f.endswith('.exr')] if os.path.isdir(sl) else []
pick=next((f for f in ['interior.exr','studio.exr','city.exr'] if f in cand), cand[0] if cand else None)
if pick: env.image=bpy.data.images.load(os.path.join(sl,pick)); wn.links.new(env.outputs['Color'],wn.nodes['Background'].inputs['Color'])
wn.nodes['Background'].inputs['Strength'].default_value=.12
sc.render.film_transparent=True
# ---------- lights: big soft key + orange / blue strip rims (helmet colours)
def area(nm,loc,rot,size,sizey,energy,col):
    L=bpy.data.lights.new(nm,'AREA'); L.shape='RECTANGLE'; L.size=size; L.size_y=sizey; L.energy=energy; L.color=col
    o=bpy.data.objects.new(nm,L); o.location=loc; o.rotation_euler=[math.radians(x) for x in rot]; sc.collection.objects.link(o); return o
def aim(o,t=(0,0,0)):
    d=Vector(t)-o.location; o.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
k1=area('key',(1.6,-2.2,2.4),(0,0,0),2.2,1.4,230,(1,1,1)); aim(k1)
f1=area('fill',(-2.4,-1.6,.6),(0,0,0),1.5,1.5,40,(1,1,1)); aim(f1)
r1=area('rimO',(-2.0,1.6,1.0),(0,0,0),.25,3.0,520,(1,.42,.05)); aim(r1)
r2=area('rimB',(2.0,1.6,.8),(0,0,0),.25,3.0,620,(.16,.35,1)); aim(r2)
top=area('top',(0,0,2.6),(0,0,0),3.0,.18,160,(1,1,1)); aim(top)
# ---------- camera
cam=bpy.data.cameras.new('cam'); cam.lens=85; co=bpy.data.objects.new('cam',cam); sc.collection.objects.link(co); sc.camera=co
co.location=(0,-3.7,.68); aim(co,(0,0,-.03))
sc.render.resolution_x=sc.render.resolution_y=size; sc.render.resolution_percentage=100
sc.render.engine='CYCLES'; cy=sc.cycles; cy.samples=spp; cy.use_denoising=True; cy.use_adaptive_sampling=True
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Punchy'
if not cpu:
    pr=bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX','CUDA'):
        try:
            pr.compute_device_type=t; pr.get_devices()
            if any(d.type==t for d in pr.devices):
                for d in pr.devices: d.use=(d.type==t)
                cy.device='GPU'; cy.denoiser='OPTIX' if t=='OPTIX' else 'OPENIMAGEDENOISE'; break
        except Exception as e: pass
webp='webp' in a[5:]
sc.render.image_settings.file_format='WEBP' if webp else 'PNG'; sc.render.image_settings.color_mode='RGBA'
if webp: sc.render.image_settings.quality=90
for i in range(first,last+1):
    piv.rotation_euler=(0,0,math.radians(i*360/nf))
    sc.render.filepath=os.path.join(out,'%s_%03d'%(name,i))
    bpy.ops.render.render(write_still=True)
    print('frame',i,flush=True)
