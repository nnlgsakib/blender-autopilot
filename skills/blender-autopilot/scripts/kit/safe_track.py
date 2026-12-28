"""Safe Track: tracking in small steps inside the open Blender, so the window stays alive. For a user who wants to watch or help.

Clip Editor, left toolbar, tab Track, panel Safe Track. Esc stops, press again to continue. Saves the file now and then.
Call install() once; it also stores itself in the .blend, to run again from the Text Editor after a restart.
"""
import bpy, time

STEP = 5
SAVE_EVERY = 100

def live(t, f):
    m = t.markers.find_frame(f)
    return bool(m and not m.mute)

class CLIP_OT_safe_track(bpy.types.Operator):
    bl_idname = "clip.safe_track"
    bl_label = "Safe Track"
    bl_description = "Continue tracking from the last tracked frame in small steps. Esc stops"
    backwards: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == 'CLIP_EDITOR' and context.space_data.clip

    def edge(self):
        fr = [m.frame for t in self.clip.tracking.tracks for m in t.markers if not m.mute]
        return (min(fr) if self.backwards else max(fr)) if fr else None

    def invoke(self, context, event):
        self.clip = context.space_data.clip
        self.last = self.clip.frame_start if self.backwards else self.clip.frame_start + self.clip.frame_duration - 1
        f = self.edge()
        if f is None or f == self.last:
            self.report({'INFO'}, "Nothing left to track in this direction"); return {'CANCELLED'}
        self.saved = f
        self.timer = context.window_manager.event_timer_add(.05, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def done(self, context, msg):
        for t in self.clip.tracking.tracks: t.frames_limit = 0; t.select = True
        context.window_manager.event_timer_remove(self.timer)
        context.workspace.status_text_set(None)
        if bpy.data.filepath: bpy.ops.wm.save_mainfile()
        self.report({'INFO'}, msg)
        return {'FINISHED'}

    def modal(self, context, event):
        if event.type == 'ESC': return self.done(context, "Stopped and saved. Press the button to continue")
        if event.type != 'TIMER': return {'RUNNING_MODAL'}
        f = self.edge(); n = min(STEP, abs(self.last - f)); alive = 0
        if n:
            for t in self.clip.tracking.tracks:
                t.select = live(t, f); t.frames_limit = n; alive += t.select
        if not n: return self.done(context, "Track finished and saved")
        context.scene.frame_set(f); context.space_data.clip_user.frame_current = f
        bpy.ops.clip.track_markers(backwards=self.backwards, sequence=True)
        g = self.edge()
        if g == f: return self.done(context, "All markers lost at frame %d. Saved" % f)
        context.workspace.status_text_set("Safe Track: frame %d, %d markers. Esc = stop" % (g, alive))
        context.scene.frame_set(g); context.area.tag_redraw()
        if abs(g - self.saved) >= SAVE_EVERY and bpy.data.filepath:
            self.saved = g; bpy.ops.wm.save_mainfile()
        return {'RUNNING_MODAL'}

class CLIP_PT_safe_track(bpy.types.Panel):
    bl_label = "Safe Track"
    bl_space_type = 'CLIP_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Track"
    bl_order = -10

    def draw(self, context):
        c = self.layout.column(align=True); c.scale_y = 1.6
        c.operator("clip.safe_track", text="Track Backward", icon='TRACKING_BACKWARDS').backwards = True
        c.operator("clip.safe_track", text="Track Forward", icon='TRACKING_FORWARDS').backwards = False

def install():
    for c in (CLIP_OT_safe_track, CLIP_PT_safe_track):
        old = getattr(bpy.types, c.__name__, None)
        if old:
            bpy.utils.unregister_class(old)
        bpy.utils.register_class(c)
    if __name__ != "__main__" and "__file__" in globals():
        t = bpy.data.texts.get("safe_track.py") or bpy.data.texts.new("safe_track.py")
        t.from_string(open(__file__, encoding="utf-8").read())


if __name__ == "__main__":
    install()
