# Phase 4E.2 — Scroll target and pulse easing

Install over Phase 4E.1 by extracting to the project root. The Paldea map card now uses Flet's dedicated ScrollKey, matching Gen VIII, instead of a generic key. The second objective click requests the same eased 420 ms shell scroll as Gen VIII, then pulses the existing marker without modifying the camera or filter.

Marker controls retain stable keys across pulse frames and use Gen VIII's 300 ms EASE_OUT_BACK scale animation. Map marker clustering, filter, zoom, and saved data are unchanged.

Verification: 34 targeted tests passed, including checks against the actual map-card key type, scroll request, and stable/eased marker controls. The native Windows UI (and rendered web UI) could not be exercised in this environment; confirm scrolling both directions and pulse appearance in UAT.
