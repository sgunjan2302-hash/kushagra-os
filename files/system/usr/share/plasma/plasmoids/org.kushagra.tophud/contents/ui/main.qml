import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support
import "ThemeTokens.js" as Tokens

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.minimumWidth: Math.ceil(leftGroup.implicitWidth + clockBtn.implicitWidth + rightGroup.implicitWidth + 32)
    Layout.preferredWidth: Layout.minimumWidth

    property string activeAppLabel: ""
    property bool aiModelActive: false
    property bool fcitxActive: false
    property bool portalReducedMotion: false
    readonly property bool reducedMotion: portalReducedMotion || (Kirigami.Units.longDuration <= 1)
    property int cmdSeq: 0
    property int otpSeq: 0
    property real rootGlobalX: 0
    property int calYear: new Date().getFullYear()
    property int calMonth: new Date().getMonth()

    // Live Android Continuity OTP Pill state (strictly RAM-only masked metadata)
    property bool otpPillVisible: false
    property bool otpPillHover: false
    property string otpSender: "Phone"
    property string otpMasked: "••••••"
    property string otpRevealedCode: ""
    property bool otpRevealed: false
    property bool otpAutoCopied: true
    property int otpAutoClearSecs: 60
    property string otpNonce: ""
    property int otpTtlMs: 4500
    property real otpProgress: 1.0
    property string otpStatusNote: ""

    SystemPalette {
        id: sysPal
        colorGroup: SystemPalette.Active
    }

    readonly property bool lightSurface: (sysPal.window.hslLightness >= 0.5)
    readonly property var pal: Tokens.palette(lightSurface)
    readonly property color fgColor: pal.ink

    onLightSurfaceChanged: {
        activeAppText.color = Qt.binding(function() { return root.fgColor; });
        Qt.callLater(function() {
            activeAppText.color = Qt.binding(function() { return root.fgColor; });
        });
    }

    readonly property rect scrGeo: (Plasmoid.containment && Plasmoid.containment.screenGeometry && Plasmoid.containment.screenGeometry.width > 0)
        ? Plasmoid.containment.screenGeometry
        : Qt.rect(0, 0, Screen.width, Screen.height)

    readonly property real idealClockX: (root.scrGeo.x + root.scrGeo.width * 0.5) - root.rootGlobalX - (clockBtn.width * 0.5)
    readonly property real minClockX: leftGroup.x + leftGroup.width + 10
    readonly property real maxClockX: Math.max(minClockX, rightGroup.x - clockBtn.width - 10)

    function updateRootGlobalX() {
        const pt = root.mapToGlobal(Qt.point(0, 0));
        if (!isNaN(pt.x)) {
            root.rootGlobalX = pt.x;
        }
    }

    onXChanged: Qt.callLater(root.updateRootGlobalX)
    onWidthChanged: Qt.callLater(root.updateRootGlobalX)
    Component.onCompleted: {
        Qt.callLater(root.updateRootGlobalX);
        root.refreshActiveApp();
        root.armOtpBridgeListener();
    }

    function activeTaskIndex() {
        const idx = tasksModel.activeTask;
        if (idx && idx.valid && tasksModel.data(idx, TaskManager.AbstractTasksModel.IsActive)) {
            return idx;
        }
        return null;
    }

    function refreshActiveApp() {
        const idx = root.activeTaskIndex();
        if (idx) {
            const raw = tasksModel.data(idx, TaskManager.AbstractTasksModel.AppName) || tasksModel.data(idx, Qt.DisplayRole) || "";
            const trimmed = String(raw || "").trim();
            if (trimmed.length > 0) {
                root.activeAppLabel = trimmed;
                return;
            }
        }
        root.activeAppLabel = "";
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    function probeTelemetry() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "sh -c 'ai=$(systemctl --user is-active --quiet k-ai-engine.service 2>/dev/null && echo active || echo idle); im=$(/usr/bin/fcitx5-remote 2>/dev/null || echo 1); rm=$(gsettings get org.gnome.desktop.interface enable-animations 2>/dev/null || echo true); printf \"%s|%s|%s\" \"$ai\" \"$im\" \"$rm\"' # probe=" + root.cmdSeq
        );
    }

    function armOtpBridgeListener() {
        if (!otpBridgeEnabled) return;
        root.otpSeq = (root.otpSeq + 1) % 100000;
        otpWaitSource.connectSource(
            "/usr/libexec/kushagra-otp-bridge --wait-event --timeout 180 # otpwait=" + root.otpSeq
        );
    }

    property bool otpBridgeEnabled: true

    function playOtpChime() {
        root.runDetached(
            "sh -c 'muted=$(awk -F= \"/^SoundMuted=/{print \\$2; exit}\" \"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra-os/appearance.conf\" 2>/dev/null || true); [ \"$muted\" = \"true\" ] && exit 0; for c in pw-play paplay; do if command -v \"$c\" >/dev/null 2>&1; then exec \"$c\" /usr/share/sounds/kushagra/stereo/outcome-success.oga; fi; done'"
        );
    }

    function showOtpPill(ev) {
        root.otpSender = String(ev.sender || "Phone");
        root.otpMasked = String(ev.masked_otp || "••••••");
        root.otpRevealedCode = "";
        root.otpRevealed = false;
        root.otpAutoCopied = Boolean(ev.auto_copied);
        root.otpAutoClearSecs = Number(ev.auto_clear_seconds || 60);
        root.otpNonce = String(ev.nonce || "");
        root.otpTtlMs = Math.max(1500, Number(ev.ttl_ms || 4500));
        root.otpStatusNote = root.otpAutoCopied
            ? ("Android Bridge · OTP Copied · Clear")
            : ("Android Bridge · OTP Ready");
        root.otpProgress = 1.0;
        root.otpPillVisible = true;
        otpHideDelayTimer.stop();
        otpCountdownTimer.restart();
        root.playOtpChime();
    }

    function hideOtpPill(clearClipboardNow) {
        otpCountdownTimer.stop();
        const nonce = root.otpNonce;
        root.otpPillVisible = false;
        root.otpRevealed = false;
        root.otpRevealedCode = "";
        if (clearClipboardNow) {
            root.runDetached("/usr/libexec/kushagra-otp-bridge --clear-clipboard --json");
        } else if (nonce.length > 0) {
            root.runDetached("/usr/libexec/kushagra-otp-bridge --dismiss " + root.shellQuote(nonce) + " --json");
        }
        root.otpNonce = "";
    }

    function copyActiveOtp() {
        if (root.otpNonce.length === 0) return;
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "/usr/libexec/kushagra-otp-bridge --copy " + root.shellQuote(root.otpNonce) + " --json # otpcopy=" + root.cmdSeq
        );
    }

    function toggleRevealActiveOtp() {
        if (root.otpRevealed) {
            root.otpRevealed = false;
            root.otpRevealedCode = "";
            return;
        }
        if (root.otpNonce.length === 0) return;
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "/usr/libexec/kushagra-otp-bridge --reveal " + root.shellQuote(root.otpNonce) + " --json # otpreveal=" + root.cmdSeq
        );
    }

    function toggleInputMethod() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "sh -c '(/usr/bin/fcitx5-remote -t >/dev/null 2>&1 || /usr/bin/dbus-send --session --type=method_call --dest=org.fcitx.Fcitx5 /controller org.fcitx.Fcitx.Controller1.Toggle >/dev/null 2>&1 || true); /usr/bin/fcitx5-remote 2>/dev/null || echo 1' # imtog=" + root.cmdSeq
        );
    }

    function buildCalendarDays(year, month) {
        const first = new Date(year, month, 1);
        const startPad = first.getDay();
        const daysInMonth = new Date(year, month + 1, 0).getDate();
        const now = new Date();
        const isCurrentMonth = (now.getFullYear() === year && now.getMonth() === month);
        const cells = [];
        for (let i = 0; i < startPad; i++) {
            cells.push({ label: "", isToday: false, valid: false });
        }
        for (let d = 1; d <= daysInMonth; d++) {
            cells.push({
                label: String(d),
                isToday: isCurrentMonth && (now.getDate() === d),
                valid: true
            });
        }
        return cells;
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            const out = String(data["stdout"] || "").trim();
            if (source.indexOf("# probe=") !== -1) {
                const parts = out.split("|");
                if (parts.length >= 2) {
                    root.aiModelActive = (parts[0].trim() === "active");
                    root.fcitxActive = (parts[1].trim() === "2");
                }
                if (parts.length >= 3) {
                    root.portalReducedMotion = (parts[2].trim().toLowerCase() === "false");
                }
            } else if (source.indexOf("# imtog=") !== -1) {
                root.fcitxActive = (out === "2");
            } else if (source.indexOf("# otpcopy=") !== -1) {
                try {
                    const parsedCopy = JSON.parse(out);
                    if (parsedCopy.ok) {
                        root.otpAutoCopied = true;
                        root.otpStatusNote = "Android Bridge · OTP Copied · Clear";
                        root.otpProgress = 1.0;
                    }
                } catch (_errCopy) {}
            } else if (source.indexOf("# otpreveal=") !== -1) {
                try {
                    const parsedRev = JSON.parse(out);
                    if (parsedRev.ok && parsedRev.otp) {
                        root.otpRevealedCode = String(parsedRev.otp);
                        root.otpRevealed = true;
                    }
                } catch (_errRev) {}
            }
            disconnectSource(source);
        }
    }

    P5Support.DataSource {
        id: otpWaitSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
            const out = String(data["stdout"] || "").trim();
            let rearmDelay = 50;
            if (out.length > 0) {
                try {
                    const ev = JSON.parse(out);
                    if (ev.event === "otp_detected" || ev.event === "otp_copied") {
                        root.showOtpPill(ev);
                    } else if (ev.event === "otp_dismissed" || ev.event === "otp_cleared") {
                        if (!ev.nonce || ev.nonce === root.otpNonce) {
                            root.otpPillVisible = false;
                            root.otpRevealed = false;
                            root.otpRevealedCode = "";
                            otpCountdownTimer.stop();
                        }
                    } else if (ev.event === "error") {
                        rearmDelay = 2500;
                    }
                } catch (_e) {
                    rearmDelay = 1500;
                }
            } else {
                rearmDelay = 1500;
            }
            otpRearmTimer.interval = rearmDelay;
            otpRearmTimer.restart();
        }
    }

    Timer {
        id: otpRearmTimer
        interval: 100
        repeat: false
        onTriggered: root.armOtpBridgeListener()
    }

    Timer {
        id: otpCountdownTimer
        interval: 50
        repeat: true
        onTriggered: {
            if (!root.otpPillVisible || root.otpPillHover) return;
            const step = 50.0 / Math.max(1500, root.otpTtlMs);
            root.otpProgress = Math.max(0.0, root.otpProgress - step);
            if (root.otpProgress <= 0.0) {
                otpCountdownTimer.stop();
                root.otpPillVisible = false;
                root.otpRevealed = false;
                root.otpRevealedCode = "";
            }
        }
    }

    Timer {
        id: otpHideDelayTimer
        interval: 180
        repeat: false
        onTriggered: {
            root.otpRevealed = false;
            root.otpRevealedCode = "";
        }
    }

    P5Support.DataSource {
        id: timeSource
        engine: "time"
        connectedSources: ["Local"]
        interval: 60000
        intervalAlignment: P5Support.Types.AlignToMinute
    }

    Timer {
        interval: 20000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.probeTelemetry()
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.VirtualDesktopInfo {
        id: virtualDesktopInfo
    }

    TaskManager.TasksModel {
        id: tasksModel
        sortMode: TaskManager.TasksModel.SortLastActivated
        groupMode: TaskManager.TasksModel.GroupDisabled
        activity: activityInfo.currentActivity
        filterByActivity: true
        filterMinimized: true
        onActiveTaskChanged: root.refreshActiveApp()
        onDataChanged: root.refreshActiveApp()
        onCountChanged: root.refreshActiveApp()
        Component.onCompleted: {
            if (tasksModel.hasOwnProperty("filterByCurrentVirtualDesktop")) {
                tasksModel.filterByCurrentVirtualDesktop = true;
            }
            root.refreshActiveApp();
        }
    }

    // Secondary context menu on right-click of System (क) button
    PlasmaCore.AppletPopup {
        id: sysMenu
        popupDirection: Qt.BottomEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        visualParent: brandArea
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false

        mainItem: Item {
            implicitWidth: 224
            implicitHeight: sysCol.implicitHeight + 12
            focus: true
            Keys.onEscapePressed: sysMenu.visible = false

            ColumnLayout {
                id: sysCol
                anchors.fill: parent
                anchors.margins: 6
                spacing: 2

                Repeater {
                    model: [
                        { sep: false, label: "Open Launchpad",      cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu" },
                        { sep: true,  label: "",                    cmd: "" },
                        { sep: false, label: "About This System",   cmd: "/usr/bin/kinfocenter" },
                        { sep: false, label: "Control Center...",   cmd: "/usr/bin/kushagra-control-center" },
                        { sep: false, label: "System Settings...",  cmd: "/usr/bin/systemsettings" },
                        { sep: true,  label: "",                    cmd: "" },
                        { sep: false, label: "Lock Screen",         cmd: "/usr/bin/loginctl lock-session" },
                        { sep: false, label: "Sleep",               cmd: "/usr/bin/systemctl suspend" },
                        { sep: false, label: "Restart...",          cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndReboot" },
                        { sep: false, label: "Shut Down...",        cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndShutdown" }
                    ]
                    delegate: Item {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: modelData.sep ? 7 : 26

                        Rectangle {
                            visible: modelData.sep
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            height: 1
                            color: root.pal.sep
                        }

                        MouseArea {
                            id: mi
                            visible: !modelData.sep
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.MenuItem
                            Accessible.name: modelData.label
                            onClicked: {
                                sysMenu.visible = false;
                                if (modelData.cmd) root.runDetached(modelData.cmd);
                            }

                            Rectangle {
                                anchors.fill: parent
                                radius: 6
                                color: mi.containsMouse ? root.pal.accent : root.pal.transparent
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.leftMargin: 10
                                text: modelData.label
                                color: mi.containsMouse ? root.pal.onAccent : root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 13
                                font.weight: Font.Normal
                            }
                        }
                    }
                }
            }
        }
    }

    // Lightweight inline month calendar popup when clicking centered clock
    PlasmaCore.AppletPopup {
        id: calPopup
        popupDirection: Qt.BottomEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        visualParent: clockBtn
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false
        onVisibleChanged: {
            if (visible) {
                const now = new Date();
                root.calYear = now.getFullYear();
                root.calMonth = now.getMonth();
            }
        }

        mainItem: Item {
            implicitWidth: 248
            implicitHeight: calCol.implicitHeight + 20
            focus: true
            Keys.onEscapePressed: calPopup.visible = false

            ColumnLayout {
                id: calCol
                anchors.fill: parent
                anchors.margins: 10
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true

                    MouseArea {
                        id: prevMoBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Previous Month"
                        onClicked: {
                            if (root.calMonth === 0) {
                                root.calMonth = 11;
                                root.calYear -= 1;
                            } else {
                                root.calMonth -= 1;
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: prevMoBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            source: "go-previous"
                            isMask: true
                            color: root.pal.ink
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: Qt.formatDate(new Date(root.calYear, root.calMonth, 1), "MMMM yyyy")
                        color: root.pal.ink
                        font.family: "Inter"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        font.features: ({ "tnum": 1 })
                    }

                    MouseArea {
                        id: nextMoBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Next Month"
                        onClicked: {
                            if (root.calMonth === 11) {
                                root.calMonth = 0;
                                root.calYear += 1;
                            } else {
                                root.calMonth += 1;
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: nextMoBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            source: "go-next"
                            isMask: true
                            color: root.pal.ink
                        }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 7
                    rowSpacing: 3
                    columnSpacing: 2

                    Repeater {
                        model: ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]
                        delegate: Text {
                            required property string modelData
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: modelData
                            color: root.pal.inkMuted
                            font.family: "Inter"
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }

                    Repeater {
                        model: root.buildCalendarDays(root.calYear, root.calMonth)
                        delegate: Item {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 24

                            Rectangle {
                                anchors.centerIn: parent
                                width: 24
                                height: 24
                                radius: 12
                                visible: modelData.isToday
                                color: root.pal.accent
                            }

                            Text {
                                anchors.centerIn: parent
                                text: modelData.label
                                color: modelData.isToday ? root.pal.onAccent : root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 11
                                font.weight: modelData.isToday ? Font.DemiBold : Font.Normal
                                font.features: ({ "tnum": 1 })
                            }
                        }
                    }
                }
            }
        }
    }

    // Live Top HUD Android Continuity OTP Liquid Glass Pill (slides directly below centered clock)
    Window {
        id: otpPillWindow
        visible: root.otpPillVisible || pillRevealContainer.opacity > 0.01
        color: root.pal.transparent
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        width: 404
        height: 68
        LayerShell.Window.layer: LayerShell.Window.LayerOverlay
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop
        LayerShell.Window.margins.top: 36
        LayerShell.Window.exclusionZone: 0
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
        LayerShell.Window.wantsToBeOnActiveScreen: true

        Item {
            id: pillRevealContainer
            anchors.fill: parent
            opacity: root.otpPillVisible ? 1.0 : 0.0
            transform: Translate {
                y: root.otpPillVisible ? 0 : -14
                Behavior on y {
                    enabled: !root.reducedMotion
                    SpringAnimation {
                        spring: Tokens.MOTION.tactileMorphSpring
                        damping: Tokens.MOTION.tactileMorphDamping
                        mass: 1.0
                        epsilon: Tokens.MOTION.pixelEpsilon
                    }
                }
            }
            Behavior on opacity {
                enabled: !root.reducedMotion
                NumberAnimation {
                    duration: root.reducedMotion ? 0 : Tokens.MOTION.snappyMicroMs
                    easing.type: Easing.OutCubic
                }
            }

            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.NoButton
                onEntered: root.otpPillHover = true
                onExited: root.otpPillHover = false
            }

            Rectangle {
                id: otpCard
                anchors.fill: parent
                anchors.margins: 4
                radius: Tokens.RADII.dialogOuter
                color: root.pal.popupBg
                border.width: 1
                border.color: root.pal.popupBorder
                clip: true

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 10
                    anchors.topMargin: 8
                    anchors.bottomMargin: 10
                    spacing: 8

                    Rectangle {
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                        radius: Tokens.RADII.dialogInner
                        color: root.pal.pillActiveBg
                        border.width: 1
                        border.color: root.pal.pillActiveBorder

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 16
                            height: 16
                            source: "smartphone"
                            fallback: "dialog-password"
                            isMask: true
                            color: root.pal.accent
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                Layout.fillWidth: true
                                text: root.otpStatusNote.length > 0
                                    ? root.otpStatusNote
                                    : (root.otpAutoCopied ? "Android Bridge · OTP Copied · Clear" : "Android Bridge · OTP Ready")
                                color: root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }

                            Text {
                                text: root.otpSender
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 10
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                        }

                        RowLayout {
                            spacing: 6

                            Text {
                                text: root.otpRevealed && root.otpRevealedCode.length > 0 ? root.otpRevealedCode : root.otpMasked
                                color: root.pal.accent
                                font.family: "Cascadia Code"
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                font.features: Tokens.TYPOGRAPHY.tabularFeatures
                            }

                            Text {
                                visible: root.otpAutoCopied && root.otpAutoClearSecs > 0
                                text: "(" + root.otpAutoClearSecs + "s)"
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 10
                                font.features: Tokens.TYPOGRAPHY.tabularFeatures
                            }
                        }
                    }

                    // 1-Click Reveal / Hide
                    MouseArea {
                        id: revealBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: root.otpRevealed ? "Hide OTP" : "Reveal OTP"
                        onClicked: root.toggleRevealActiveOtp()

                        Rectangle {
                            anchors.fill: parent
                            radius: Tokens.RADII.dialogInner
                            color: revealBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                            border.width: 1
                            border.color: root.pal.pillBorder
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 13
                            height: 13
                            source: root.otpRevealed ? "password-show-off" : "password-show-on"
                            isMask: true
                            color: root.pal.ink
                        }
                    }

                    // 1-Click Copy
                    MouseArea {
                        id: copyBtn
                        Layout.preferredHeight: 26
                        Layout.preferredWidth: Math.ceil(copyLbl.implicitWidth) + 14
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Copy OTP"
                        onClicked: root.copyActiveOtp()

                        Rectangle {
                            anchors.fill: parent
                            radius: Tokens.RADII.dialogInner
                            color: copyBtn.containsMouse ? root.pal.accentHover : root.pal.accent
                        }

                        Text {
                            id: copyLbl
                            anchors.centerIn: parent
                            text: root.otpAutoCopied ? "Copied" : "Copy"
                            color: root.pal.onAccent
                            font.family: "Inter"
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                    }

                    // 1-Click Clear & Dismiss
                    MouseArea {
                        id: dismissBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Clear and dismiss OTP notification"
                        onClicked: root.hideOtpPill(root.otpAutoCopied)

                        Rectangle {
                            anchors.fill: parent
                            radius: Tokens.RADII.dialogInner
                            color: dismissBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                            border.width: 1
                            border.color: root.pal.pillBorder
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            source: "window-close-symbolic"
                            fallback: "dialog-close"
                            isMask: true
                            color: root.pal.ink
                        }
                    }
                }

                // Bottom 4.5s progress bar track (zero-overshoot linear/damped decay)
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 3
                    color: root.pal.pillBg

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: Math.max(0, Math.round(parent.width * root.otpProgress))
                        color: root.pal.accent
                    }
                }
            }
        }
    }

    // LEFT GROUP: क System Button + Spatial Workspace Pills + Active Focused App Name
    RowLayout {
        id: leftGroup
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: 4
        spacing: 6
        onWidthChanged: Qt.callLater(root.updateRootGlobalX)

        MouseArea {
            id: brandArea
            Layout.preferredWidth: 26
            Layout.preferredHeight: 24
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Kushagra System Launcher"
            onClicked: function (mouse) {
                calPopup.visible = false;
                if (mouse.button === Qt.RightButton) {
                    sysMenu.visible = !sysMenu.visible;
                } else {
                    sysMenu.visible = false;
                    root.runDetached(
                        "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu"
                    );
                }
            }

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Kushagra Launchpad"
                subText: "Click to toggle Launchpad · Right-click for System Menu"
            }

            Rectangle {
                anchors.fill: parent
                radius: 6
                color: (brandArea.containsMouse || sysMenu.visible) ? root.pal.pillHover : root.pal.transparent
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: 16
                height: 16
                source: Qt.resolvedUrl("emblem.svg")
                isMask: true
                color: root.fgColor
            }
        }

        // Spatial Workspaces (1 · 2 · 3 + quick add)
        RowLayout {
            id: spacesRow
            spacing: 3

            Repeater {
                model: Math.min(8, Math.max(1, virtualDesktopInfo.numberOfDesktops))
                delegate: MouseArea {
                    id: wsBtn
                    required property int index
                    readonly property bool isCurrent: index < virtualDesktopInfo.desktopIds.length
                        && virtualDesktopInfo.desktopIds[index] === virtualDesktopInfo.currentDesktop

                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Switch to Workspace " + (index + 1)
                    onClicked: root.runDetached(
                        "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /KWin org.kde.KWin.setCurrentDesktop int32:" + (index + 1)
                    )

                    PlasmaCore.ToolTipArea {
                        anchors.fill: parent
                        z: -1
                        mainText: "Workspace " + (index + 1)
                        subText: "Switch virtual desktop"
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 6
                        color: wsBtn.isCurrent
                            ? root.pal.pillActiveBg
                            : (wsBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                        border.width: wsBtn.isCurrent ? 1 : 0
                        border.color: wsBtn.isCurrent ? root.pal.pillActiveBorder : root.pal.transparent
                    }

                    Text {
                        anchors.centerIn: parent
                        text: String(index + 1)
                        color: wsBtn.isCurrent ? root.pal.accent : root.fgColor
                        opacity: wsBtn.isCurrent ? 1.0 : 0.78
                        font.family: "Inter"
                        font.pixelSize: 11
                        font.weight: wsBtn.isCurrent ? Font.DemiBold : Font.Medium
                        font.features: ({ "tnum": 1 })
                    }
                }
            }

            MouseArea {
                id: addSpaceBtn
                visible: virtualDesktopInfo.numberOfDesktops < 8
                Layout.preferredWidth: 22
                Layout.preferredHeight: 22
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: "Add virtual desktop workspace"
                onClicked: root.runDetached(
                    "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager.createDesktop uint32:" + virtualDesktopInfo.numberOfDesktops + " string:\"Workspace " + (virtualDesktopInfo.numberOfDesktops + 1) + "\""
                )

                PlasmaCore.ToolTipArea {
                    anchors.fill: parent
                    z: -1
                    mainText: "Add Workspace"
                    subText: "Create a new virtual desktop"
                }

                Rectangle {
                    anchors.fill: parent
                    radius: 6
                    color: addSpaceBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                }

                Text {
                    anchors.centerIn: parent
                    text: "+"
                    color: root.fgColor
                    opacity: 0.80
                    font.family: "Inter"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }
            }
        }

        // Subtle divider between workspaces and active window title
        Rectangle {
            visible: root.activeAppLabel.length > 0
            Layout.preferredWidth: 1
            Layout.preferredHeight: 14
            Layout.leftMargin: 2
            Layout.rightMargin: 2
            color: root.pal.sep
        }

        // Focused Active App Title (SemiBold 600, elided text only)
        Text {
            id: activeAppText
            visible: root.activeAppLabel.length > 0
            Layout.maximumWidth: 172
            text: root.activeAppLabel
            color: root.fgColor
            font.family: "Inter"
            font.pixelSize: 13
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            onVisibleChanged: {
                if (visible) {
                    color = Qt.binding(function() { return root.fgColor; });
                }
            }
            onTextChanged: {
                if (visible) {
                    color = Qt.binding(function() { return root.fgColor; });
                }
            }

            Binding {
                target: activeAppText
                property: "color"
                value: root.fgColor
                when: activeAppText.visible
                restoreMode: Binding.RestoreNone
            }
        }
    }

    // CENTER: Screen-centered tabular-nums Date & Time (Regular 400)
    MouseArea {
        id: clockBtn
        x: Math.round(Math.max(root.minClockX, Math.min(root.maxClockX, root.idealClockX)))
        anchors.verticalCenter: parent.verticalCenter
        width: Math.ceil(clockLabel.implicitWidth) + 14
        height: 24
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Date and Time: " + clockLabel.text
        onClicked: {
            sysMenu.visible = false;
            calPopup.visible = !calPopup.visible;
        }

        Rectangle {
            anchors.fill: parent
            radius: 6
            color: (clockBtn.containsMouse || calPopup.visible) ? root.pal.pillHover : root.pal.transparent
        }

        Text {
            id: clockLabel
            anchors.centerIn: parent
            text: {
                const dt = (timeSource.data && timeSource.data["Local"] && timeSource.data["Local"]["DateTime"])
                    ? timeSource.data["Local"]["DateTime"]
                    : new Date();
                return Qt.formatDateTime(dt, "ddd d MMM  h:mm AP");
            }
            color: root.fgColor
            font.family: "Inter"
            font.pointSize: 10
            font.weight: Font.Normal
            font.features: ({ "tnum": 1 })
        }
    }

    // RIGHT GROUP: AI साथी Telemetry Pill + Bilingual अ / A Switcher before System Tray & Control Pill
    RowLayout {
        id: rightGroup
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        anchors.rightMargin: 6
        spacing: 6
        onWidthChanged: Qt.callLater(root.updateRootGlobalX)

        MouseArea {
            id: aiPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(aiInner.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(aiInner.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "AI साथी (" + (root.aiModelActive ? "Active" : "0 MB idle") + ")"
            onClicked: root.runDetached("/usr/bin/k-ai-drawer")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "AI साथी"
                subText: root.aiModelActive
                    ? "Local engine active · Click to open (Meta+Space)"
                    : "0 MB idle · Click to open (Meta+Space)"
            }

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: aiPill.containsMouse ? root.pal.pillHover : root.pal.pillBg
                border.width: 1
                border.color: root.pal.pillBorder
            }

            RowLayout {
                id: aiInner
                anchors.centerIn: parent
                spacing: 5

                Kirigami.Icon {
                    Layout.preferredWidth: 14
                    Layout.preferredHeight: 14
                    source: Qt.resolvedUrl("kai-mark.svg")
                    isMask: false
                }

                Text {
                    text: "AI साथी"
                    color: root.fgColor
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }

                Rectangle {
                    Layout.alignment: Qt.AlignVCenter
                    width: 6
                    height: 6
                    radius: 3
                    color: root.aiModelActive ? root.pal.emerald : root.pal.inkMuted
                }

                Text {
                    text: root.aiModelActive ? "Active" : "0 MB"
                    color: root.aiModelActive ? root.pal.emerald : root.pal.inkMuted
                    font.family: "Inter"
                    font.pixelSize: 10
                    font.weight: Font.Medium
                    font.features: ({ "tnum": 1 })
                }
            }
        }

        MouseArea {
            id: langPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(langText.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(langText.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: root.fcitxActive ? "Input Language: Devanagari Hindi active" : "Input Language: English / Hindi toggle"
            onClicked: root.toggleInputMethod()

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Input Method (Fcitx5)"
                subText: root.fcitxActive ? "Devanagari (हिन्दी) active · Click to switch" : "English active · Click to switch to हिन्दी"
            }

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: root.fcitxActive
                    ? root.pal.pillActiveBg
                    : (langPill.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                border.width: 1
                border.color: root.fcitxActive ? root.pal.pillActiveBorder : root.pal.pillBorder
            }

            Text {
                id: langText
                anchors.centerIn: parent
                text: root.fcitxActive ? "अ · HI" : "अ / A"
                color: root.fcitxActive ? root.pal.accent : root.fgColor
                font.family: "Inter"
                font.pixelSize: 11
                font.weight: Font.Medium
            }
        }
    }
}
