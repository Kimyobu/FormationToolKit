"""Position-only edits for existing, selected RCSA objects."""
import math
import numpy as np


def drones(context):
    return [o for o in context.selected_objects
            if getattr(getattr(o, 'rcsa', None), 'is_drone', False)]


def partition(context, ordered):
    chosen = set(drones(context))
    if not chosen:
        raise ValueError("Select RCSA drones in Object Mode first.")
    if chosen.difference(ordered):
        raise ValueError("Select drones from the active RCSA Target Folder only.")
    return ([o for o in ordered if o in chosen],
            [o for o in ordered if o not in chosen])


def location_channels(obj):
    ad = obj.animation_data
    if not ad:
        return set()
    if ad.nla_tracks or any(f.data_path == 'location' for f in ad.drivers):
        raise ValueError(f"{obj.name}: check NLA tracks or location drivers.")
    action = ad.action
    if not action:
        return set()
    if action.library or action.users - int(action.use_fake_user) > 1:
        raise ValueError(f"{obj.name}: use an editable, single-user action.")
    if hasattr(ad, 'action_slot_handle') and getattr(action,'is_action_layered',hasattr(action,'layers')):
        curves = [f for layer in action.layers for strip in layer.strips
                  for bag in getattr(strip,'channelbags',())
                  if bag.slot_handle == ad.action_slot_handle for f in bag.fcurves]
    else:
        curves = getattr(action, 'fcurves', ())
    channels = set()
    for f in curves:
        if f.data_path != 'location':
            continue
        if f.lock or f.mute or f.modifiers or f.sampled_points or (f.group and f.group.lock):
            raise ValueError(f"{obj.name}: location curves must be editable.")
        if f.keyframe_points:
            channels.add(f.array_index)
    return channels


def apply(scene, chosen, others, points, preview, show):
    if not chosen or len(chosen) != len(points):
        raise ValueError("Formation must have exactly one point per selected drone.")
    frame = scene.frame_current
    if scene.frame_subframe:
        raise ValueError("Move to an integer frame.")
    pending = []
    for obj in chosen:
        if (obj.library or obj.parent or obj.constraints or obj.children
                or len(obj.users_scene) != 1 or any(obj.lock_location)
                or obj.delta_location.length > 1e-7):
            raise ValueError(f"{obj.name}: need an independent drone with unlocked location.")
        pending.append((obj, location_channels(obj), tuple(obj.location)))

    # Deterministic nearest remaining point, with drone numbers breaking ties.
    targets = [tuple(row) for row in points.astype(np.float32)]
    remaining = targets.copy()
    assignments = []
    for obj, channels, start in pending:
        idx = min(range(len(remaining)), key=lambda i: math.dist(start, remaining[i]))
        assignments.append((obj, channels, remaining.pop(idx)))

    fixed = [tuple(obj.matrix_world.translation) for obj in others]
    spacing = min((math.dist(pt, q) for i, pt in enumerate(targets)
                   for q in fixed + targets[:i]), default=math.inf)
    info = ['Preview' if preview else 'Keyed location', f'{len(chosen)} selected',
            f'Frame {frame}', f'{len(others)} unchanged']
    if math.isfinite(spacing):
        info.append(f'Nearest to selected {spacing:.4f} m')
        if spacing < scene.rcsa_safety_prox_dist - 1e-5:
            info.append('WARNING: endpoint spacing below RCSA minimum')
    info.append('Paths not checked')
    if preview:
        return show(info)
    for obj, channels, target in assignments:
        if frame > 0:
            for axis in range(3):
                if axis not in channels:
                    if not obj.keyframe_insert(data_path='location', index=axis, frame=0):
                        raise RuntimeError(f"Cannot store initial pose on {obj.name}. Undo.")
        obj.location = target
        if not obj.keyframe_insert(data_path='location', frame=frame):
            raise RuntimeError(f"Cannot key {obj.name}. Undo.")
    scene.frame_set(frame)
    show(info)
