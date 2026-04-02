import bpy
import os

# --- Configuration ---
FBX_DIR = r"c:\Users\sbava\OneDrive\Documents\animm"
# The list of animations to combine. 'main' should be first as it contains the skin.
ANIMATION_LIST = [
    "main", 
    "Waving", 
    
    "Talking"
] 
OUTPUT_FILE = os.path.join(FBX_DIR, "final_export.mp4")
BACKGROUND_IMAGE = r"c:\Users\sbava\OneDrive\Documents\animm\bg.jpg"  # <-- PASTE YOUR IMAGE PATH HERE
BLEND_FRAMES = 10 # Number of frames for smooth transition

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    # Also clear orphan data
    for block in bpy.data.actions:
        bpy.data.actions.remove(block)
    for block in bpy.data.armatures:
        bpy.data.armatures.remove(block)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)

def setup_camera_and_light(target_obj=None):
    # Add a basic light
    if not any(obj.type == 'LIGHT' for obj in bpy.data.objects):
        bpy.ops.object.light_add(type='SUN', location=(5, -5, 10))
    
    # Add a camera if one doesn't exist
    if not any(obj.type == 'CAMERA' for obj in bpy.data.objects):
        bpy.ops.object.camera_add()
        cam = bpy.context.object
        bpy.context.scene.camera = cam
    else:
        cam = next(obj for obj in bpy.data.objects if obj.type == 'CAMERA')
    
    cam.data.lens = 70 # Zoom in focal length (makes character look bigger/flatter)

    # Position camera based on target object (the character)
    if target_obj:
        # Move camera for a good full-body shot
        cam.location = (0, -7.5, 1.2)
        
        # Create a "Look At" target if it doesn't exist
        look_at_name = "CameraTarget"
        look_at = bpy.data.objects.get(look_at_name)
        if not look_at:
            look_at = bpy.data.objects.new(look_at_name, None)
            bpy.context.collection.objects.link(look_at)
        
        # Position target at chest height (~1.0m)
        look_at.location = (0, 0, 1.0)
        
        # Add or update Track To constraint
        constraint = cam.constraints.get("TrackBody")
        if not constraint:
            constraint = cam.constraints.new(type='TRACK_TO')
            constraint.name = "TrackBody"
        
        constraint.target = look_at
        constraint.track_axis = 'TRACK_NEGATIVE_Z'
        constraint.up_axis = 'UP_Y'

    # Add background image if path is provided
    if BACKGROUND_IMAGE and os.path.exists(BACKGROUND_IMAGE):
        # Create a plane for the background
        # Move it further back (20m) and center vertically (1.2m)
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 25, 1.2))
        bg_plane = bpy.context.object
        bg_plane.name = "BackgroundPlane"
        # Rotate -90 on X so the "front" faces the camera at -Y
        bg_plane.rotation_euler = (-1.5708, 0, 0) 
        
        # Scale it large enough to cover the background (approx 16:9)
        bg_plane.scale[0] = 60
        bg_plane.scale[1] = 35
        bg_plane.scale[2] = 1
        
        # Create material for texture
        mat = bpy.data.materials.new(name="BG_Material")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        
        # Clear existing nodes
        for n in nodes: nodes.remove(n)
        
        # Add nodes
        node_tex = nodes.new(type='ShaderNodeTexImage')
        node_tex.image = bpy.data.images.load(BACKGROUND_IMAGE)
        node_emit = nodes.new(type='ShaderNodeEmission') # Use emission so it's bright
        node_out = nodes.new(type='ShaderNodeOutputMaterial')
        
        links.new(node_tex.outputs['Color'], node_emit.inputs['Color'])
        links.new(node_emit.outputs['Emission'], node_out.inputs['Surface'])
        
        bg_plane.data.materials.append(mat)

def import_fbx(filepath):
    bpy.ops.import_scene.fbx(filepath=filepath)
    return bpy.context.selected_objects

def combine_animations():
    clear_scene()
    
    main_armature = None
    current_frame = 1
    
    for i, anim_name in enumerate(ANIMATION_LIST):
        fbx_path = os.path.join(FBX_DIR, f"{anim_name}.fbx")
        if not os.path.exists(fbx_path):
            print(f"Warning: {fbx_path} not found. Skipping.")
            continue
            
        print(f"Processing: {anim_name}")
        imported_objs = import_fbx(fbx_path)
        
        # Find the armature
        imp_armature = next((obj for obj in imported_objs if obj.type == 'ARMATURE'), None)
        if not imp_armature:
            continue
            
        if i == 0:
            main_armature = imp_armature
            if not main_armature.animation_data:
                main_armature.animation_data_create()
            
            action = main_armature.animation_data.action
            if action:
                # Top track for first animation
                track = main_armature.animation_data.nla_tracks.new()
                track.name = f"Track_{i}"
                strip = track.strips.new(action.name, 1, action)
                strip.blend_type = 'REPLACE'
                strip.extrapolation = 'NOTHING'
                
                main_armature.animation_data.action = None
                current_frame = int(strip.frame_end)
        else:
            if imp_armature.animation_data and imp_armature.animation_data.action:
                new_action = imp_armature.animation_data.action
                new_action.name = f"Anim_{anim_name}"
                
                # Each animation gets a NEW track ABOVE the previous one
                # Blender adds new tracks at the top by default
                track = main_armature.animation_data.nla_tracks.new()
                track.name = f"Track_{i}"
                
                # Start frame overlaps the previous one
                start_f = current_frame - BLEND_FRAMES
                strip = track.strips.new(new_action.name, start_f, new_action)
                
                # Blend in over the track below
                strip.blend_type = 'REPLACE'
                strip.blend_in = BLEND_FRAMES
                strip.extrapolation = 'NOTHING'
                
                current_frame = int(strip.frame_end)
            
            # Delete the temporary imported objects (except the main one)
            bpy.ops.object.select_all(action='DESELECT')
            for obj in imported_objs:
                if obj != main_armature and obj.parent != main_armature: # Basic check to not delete main character parts
                    # We need to be careful not to delete meshes parented to the new armature if they were imported
                    # But the prompt says others are skinless.
                    obj.select_set(True)
            bpy.ops.object.delete()

    # Set scene frame range
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = max(1, current_frame - 1)
    
    setup_camera_and_light(main_armature)

def configure_render():
    scene = bpy.context.scene
    
    # Use Workbench for maximum speed
    scene.render.engine = 'BLENDER_WORKBENCH'
    
    # Try to set Workbench to show Materials with Textures enabled
    try:
        if hasattr(scene, "display_settings") and hasattr(scene.display_settings, "shading"):
            scene.display_settings.shading.color_type = 'MATERIAL'
            scene.display_settings.shading.light = 'FLAT'
            # Enable textures in material mode
            scene.display_settings.shading.show_textures = True
    except:
        pass
    scene.render.filepath = OUTPUT_FILE
    
    # Format settings: FFmpeg Video
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM' # Quality
    
    # Resolution (Full HD)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100

def run():
    combine_animations()
    configure_render()
    print(f"Rendering to: {OUTPUT_FILE}")
    bpy.ops.render.render(animation=True)
    print("Export Complete!")

if __name__ == "__main__":
    run()
