// Kushagra OS v1.2.0 — Calibrated Qt6 Spring Physics & Reduced-Motion Singleton
// Calibrated empirically against Qt 6.11 QQuickSpringAnimation for 2%-settling bounds
// with epsilon: 0.25 px (spatial) / 0.005 (scale) and org.freedesktop.appearance.reduced-motion support.
pragma Singleton
import QtQuick
import org.kde.kirigami as Kirigami

QtObject {
    id: motion

    // Updated at startup by app host via org.freedesktop.appearance.reduced-motion portal query,
    // combined with Kirigami.Units.longDuration === 0 when desktop animations are disabled.
    property bool portalReducedMotion: false
    readonly property bool reducedMotion: portalReducedMotion || (Kirigami.Units.longDuration <= 1)

    // Standard Qt6 settling tolerances
    readonly property real pixelEpsilon: 0.25
    readonly property real scaleEpsilon: 0.005

    // 1. SnappyMicro (~165 ms 2%-settle target: micro-interactions, pills, press/hover states)
    readonly property real snappyMicroSpring: 14.0
    readonly property real snappyMicroDamping: 0.55
    readonly property var snappyMicro: ({
        "name": "SnappyMicro",
        "spring": motion.snappyMicroSpring,
        "damping": motion.snappyMicroDamping,
        "mass": 1.0,
        "epsilon": motion.pixelEpsilon,
        "scaleEpsilon": motion.scaleEpsilon,
        "settleMs": 165,
        "durationMs": motion.reducedMotion ? 0 : 165
    })

    // 2. TactileMorph (~226 ms 2%-settle target: tab switches, drawer cards, morphing panes)
    readonly property real tactileMorphSpring: 9.0
    readonly property real tactileMorphDamping: 0.65
    readonly property var tactileMorph: ({
        "name": "TactileMorph",
        "spring": motion.tactileMorphSpring,
        "damping": motion.tactileMorphDamping,
        "mass": 1.0,
        "epsilon": motion.pixelEpsilon,
        "scaleEpsilon": motion.scaleEpsilon,
        "settleMs": 226,
        "durationMs": motion.reducedMotion ? 0 : 226
    })

    // 3. SpatialOverview (~255 ms 2%-settle target: sheet transitions, drawer entry, overview layout)
    readonly property real spatialOverviewSpring: 9.5
    readonly property real spatialOverviewDamping: 0.78
    readonly property var spatialOverview: ({
        "name": "SpatialOverview",
        "spring": motion.spatialOverviewSpring,
        "damping": motion.spatialOverviewDamping,
        "mass": 1.0,
        "epsilon": motion.pixelEpsilon,
        "scaleEpsilon": motion.scaleEpsilon,
        "settleMs": 255,
        "durationMs": motion.reducedMotion ? 0 : 255
    })

    // 4. CriticallyDamped (~178 ms zero-overshoot settle: progress bars, clip-bounded elements)
    readonly property real criticallyDampedSpring: 19.5
    readonly property real criticallyDampedDamping: 1.0
    readonly property var criticallyDamped: ({
        "name": "CriticallyDamped",
        "spring": motion.criticallyDampedSpring,
        "damping": motion.criticallyDampedDamping,
        "mass": 1.0,
        "epsilon": motion.pixelEpsilon,
        "scaleEpsilon": motion.scaleEpsilon,
        "settleMs": 178,
        "durationMs": motion.reducedMotion ? 0 : 178
    })

    readonly property Component snappyMicroAnimation: Component {
        SpringAnimation {
            spring: motion.snappyMicroSpring
            damping: motion.snappyMicroDamping
            mass: 1.0
            epsilon: motion.pixelEpsilon
        }
    }

    readonly property Component tactileMorphAnimation: Component {
        SpringAnimation {
            spring: motion.tactileMorphSpring
            damping: motion.tactileMorphDamping
            mass: 1.0
            epsilon: motion.pixelEpsilon
        }
    }

    readonly property Component spatialOverviewAnimation: Component {
        SpringAnimation {
            spring: motion.spatialOverviewSpring
            damping: motion.spatialOverviewDamping
            mass: 1.0
            epsilon: motion.pixelEpsilon
        }
    }

    readonly property Component criticallyDampedAnimation: Component {
        SpringAnimation {
            spring: motion.criticallyDampedSpring
            damping: motion.criticallyDampedDamping
            mass: 1.0
            epsilon: motion.pixelEpsilon
        }
    }

    function effectiveDuration(ms) {
        return motion.reducedMotion ? 0 : Math.max(0, Number(ms || 0))
    }

    function curveByName(name) {
        if (name === "SnappyMicro" || name === "snappyMicro") return motion.snappyMicro
        if (name === "TactileMorph" || name === "tactileMorph") return motion.tactileMorph
        if (name === "SpatialOverview" || name === "spatialOverview") return motion.spatialOverview
        if (name === "CriticallyDamped" || name === "criticallyDamped") return motion.criticallyDamped
        return motion.tactileMorph
    }
}
