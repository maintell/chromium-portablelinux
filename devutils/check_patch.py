#!/usr/bin/env python3
# ponytail: minimal linux port - only PATCH path windows->portablelinux + reuse 56-key checks; no new abstraction, stdlib only
"""fp-fingerprint.patch mandatory quality gate.

Static checks only (fast, <1s). Run before every commit touching the
patch (see .git/hooks/pre-commit and AGENTS.md rules). The dynamic
checks (patch applies + builds, CDP smoke/regression) are enforced by
the build pipeline and the task rules.

Exit code 0 = pass, 1 = fail (with reasons).
"""

import io
import os
import re
import sys

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PATCH = os.path.join(REPO, 'patches', 'ungoogled-chromium', 'portablelinux', 'fp-fingerprint.patch')
SERIES = os.path.join(REPO, 'patches', 'series')
GEN6 = os.path.join(REPO, 'devutils', 'gen_patch6.py')

# All known FP_CONFIG keys; keep in sync with gen_patch6.py EXPECTED_KEYS.
EXPECTED_KEYS = [
    "hardware_concurrency", "device_memory", "max_touch_points",
    "screen_width", "screen_height", "screen_avail_width", "screen_avail_height",
    "screen_color_depth", "audio_sample_rate", "audio_max_channels",
    "audio_output_latency_ms", "webgl_max_texture_size",
    "webgl_max_renderbuffer_size", "webgl_max_viewport_dims",
    "webgl_aliased_point_size_range", "webgl_aliased_line_width_range",
    "webgl_vendor", "webgl_renderer", "webgl_extensions",
    "geo_latitude", "geo_longitude", "geo_accuracy",
    "speech_voices_count", "speech_voices_lang",
    "media_devices_audio_input", "media_devices_video_input", "media_devices_audio_output",
    "canvas_noise_seed", "canvas_noise_strength", "tz_id", "fonts_blocklist",
    "net_effective_type", "net_rtt_ms", "net_downlink_mbps",
    "permissions_status", "storage_usage_bytes", "storage_quota_bytes",
    "perf_now_precision_ms", "media_codecs_denylist", "prefers_color_scheme",
    "do_not_track", "webrtc_ip",
    "audio_data_seed", "audio_data_strength", "measure_text_seed",
    "fonts_whitelist", "webgl_shader_precision_highp",
    "battery_charging", "battery_level",
    "webgpu_vendor", "webgpu_architecture", "webgpu_device", "webgpu_description",
    "webgpu_features", "webgpu_limits",
    "client_rects_seed",
]

# Debug residue patterns that must NEVER appear in the patch.
DEBUG_PATTERNS = [
    r'm6_sentinel', r'fp_dbg', r'sentinel',
    r'fopen\("F:', r'LOG\(ERROR\).*fp', r'printf\("fp',
]


def main():
    failures = []

    # 1. patch + series + generator exist
    if not os.path.exists(PATCH):
        failures.append('patch file missing')
    if not os.path.exists(SERIES):
        failures.append('series file missing')
    if not os.path.exists(GEN6):
        failures.append('devutils/gen_patch6.py missing (generator must be versioned)')

    if os.path.exists(SERIES):
        series = io.open(SERIES, encoding='utf-8', errors='replace').read()
        if 'fp-fingerprint.patch' not in series:
            failures.append('fp-fingerprint.patch not referenced in patches/series')

    if os.path.exists(PATCH):
        p = io.open(PATCH, encoding='utf-8', errors='replace').read()

        # 2. header guide
        if 'MERGE/UPGRADE GUIDE' not in p:
            failures.append('header MERGE/UPGRADE GUIDE missing')

        # 3. per-file doc blocks: every diff segment must have a doc block
        segs = re.split(r'(?m)^--- a/', p)
        files = [s.split('\n')[0].strip() for s in segs[1:]]
        doc_count = len(re.findall(r'(?m)^# --- ', p))
        if len(files) != doc_count:
            failures.append(
                f'doc/segment mismatch: {doc_count} doc blocks vs {len(files)} file segments')

        # 4. no empty segments (no +/- lines)
        for seg in segs[1:]:
            has_plus = re.search(r'(?m)^\+', seg) is not None
            has_minus = re.search(r'(?m)^-', seg) is not None
            if not has_plus and not has_minus:
                first = seg.split('\n')[0].strip()
                failures.append(f'empty segment: {first[:60]}')
                break

        # 5. completeness: all keys present
        missing = [k for k in EXPECTED_KEYS if k not in p]
        if missing:
            failures.append(f'missing config keys in patch: {missing}')

        # 6. debug residue
        for pat in DEBUG_PATTERNS:
            if re.search(pat, p):
                failures.append(f'debug residue pattern found: {pat}')

        # 7. hunks present and well-formed
        hunks = len(re.findall(r'(?m)^@@ ', p))
        if hunks == 0:
            failures.append('no hunks in patch')
        # every hunk header must be preceded by ---/+++ file headers (loose sanity)
        if p.count('\n--- a/') != p.count('\n+++ b/'):
            failures.append('mismatched --- a/ vs +++ b/ header counts')

        # 8. integration doc sync: every config key must be documented in
        # INTEGRATION.md (spec table §4.4 / capability matrix §5) with
        # type/range/constraint - new keys without doc update fail here.
        integ_path = os.path.join(REPO, 'INTEGRATION.md')
        if os.path.exists(integ_path):
            integ = io.open(integ_path, encoding='utf-8', errors='replace').read()
            doc_missing = [k for k in EXPECTED_KEYS if k not in integ]
            if doc_missing:
                failures.append(
                    f'INTEGRATION.md missing keys (must update §4.4/§5/§6): {doc_missing}')
        else:
            failures.append('INTEGRATION.md missing (business handoff doc required)')

    if failures:
        print('PATCH CHECK FAILED:')
        for f in failures:
            print('  -', f)
        print('Fix before committing (--no-verify only for emergencies).')
        return 1

    print(f'PATCH CHECK PASSED: {len(EXPECTED_KEYS)} keys, hunks ok, docs ok, no residue')
    return 0


if __name__ == '__main__':
    sys.exit(main())
