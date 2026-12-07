import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 20
    Layout.preferredWidth: 20
    Layout.maximumWidth: 20

    property int glassLevel: 50
    property int cmdSeq: 0

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    readonly property color primaryInk: lightSurface ? "#0F172A" : "#F8FAFC"
    readonly property color mutedInk: lightSurface ? "#475569" : "#98A1B2"
    readonly property color subtleFill: lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.07) : Qt.rgba(1, 1, 1, 0.07)
    readonly property color subtleHoverFill: lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.14)

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("--get") !== -1) {
                const parsed = parseInt(String(data["stdout"] || "50").trim(), 10);
                if (!isNaN(parsed)) root.glassLevel = Math.max(0, Math.min(100, parsed));
            }
            disconnectSource(source);
        }
    }

    function refreshGlassLevel() {
        execSource.connectSource(
            "/usr/bin/kushagra-liquid-glass --get"
        );
    }

    function applyGlassLevel(val) {
        const v = Math.max(0, Math.min(100, Math.round(val)));
        root.glassLevel = v;
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "nohup /usr/bin/kushagra-liquid-glass " + v + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq
        );
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    QQC2.Popup {
        id: ccPopup
        x: Math.min(0, root.width - width)
        y: root.height + 4
        width: 268
        padding: 12
        closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutsideParent
        onOpened: root.refreshGlassLevel()

        background: Rectangle {
            radius: 14
            color: root.lightSurface ? Qt.rgba(0.96, 0.97, 0.99, 0.94) : Qt.rgba(0.11, 0.13, 0.18, 0.90)
            border.width: 1
            border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.16) : Qt.rgba(1, 1, 1, 0.22)
        }

        contentItem: ColumnLayout {
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Control Center"
                    color: root.primaryInk
                    font.family: "Inter"
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    Layout.fillWidth: true
                }
                Text {
                    text: root.glassLevel <= 20 ? "Clear" : (root.glassLevel >= 80 ? "Tinted" : "Balanced")
                    color: root.lightSurface ? "#007AFF" : "#60A5FA"
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.Medium
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 66
                radius: 10
                color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.05) : Qt.rgba(1, 1, 1, 0.06)
                border.width: 1
                border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.10) : Qt.rgba(1, 1, 1, 0.10)

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 9
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "Liquid Glass"
                            color: root.primaryInk
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: root.glassLevel + "%"
                            color: root.mutedInk
                            font.family: "Inter"
                            font.pixelSize: 11
                        }
                    }

                    QQC2.Slider {
                        id: glassSlider
                        Layout.fillWidth: true
                        from: 0
                        to: 100
                        stepSize: 1
                        value: root.glassLevel
                        onMoved: root.applyGlassLevel(value)
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: [
                        { label: "Clear", val: 0 },
                        { label: "Balanced", val: 50 },
                        { label: "Tinted", val: 100 }
                    ]
                    delegate: MouseArea {
                        required property var modelData
                        readonly property bool activePreset: Math.abs(root.glassLevel - modelData.val) <= 10
                        Layout.fillWidth: true
                        height: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Liquid Glass " + modelData.label
                        onClicked: root.applyGlassLevel(modelData.val)

                        Rectangle {
                            anchors.fill: parent
                            radius: 7
                            color: parent.activePreset
                                ? "#0A84FF"
                                : (parent.containsMouse ? root.subtleHoverFill : root.subtleFill)
                        }
                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            color: parent.activePreset ? "#FFFFFF" : root.primaryInk
                            font.family: "Inter"
                            font.pixelSize: 11
                            font.weight: Font.Medium
                        }
                    }
                }
            }

            MouseArea {
                id: fullBtn
                Layout.fillWidth: true
                height: 28
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: "Open Kushagra Control Center"
                onClicked: {
                    ccPopup.close();
                    root.runDetached("/usr/bin/kushagra-control-center");
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    color: fullBtn.containsMouse ? root.subtleHoverFill : root.subtleFill
                }
                Text {
                    anchors.centerIn: parent
                    text: "Kushagra Control Center..."
                    color: root.primaryInk
                    font.family: "Inter"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }
            }
        }
    }

    MouseArea {
        id: hit
        anchors.centerIn: parent
        width: 20
        height: 22
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Control Center"
        onClicked: {
            if (ccPopup.visible) ccPopup.close(); else ccPopup.open();
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "Control Center"
            subText: "Liquid Glass Transparency & System Controls"
        }

        Rectangle {
            anchors.fill: parent
            radius: 5
            color: (hit.containsMouse || ccPopup.visible) ? root.subtleHoverFill : "transparent"
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: 16
            height: 16
            source: Qt.resolvedUrl("sliders.svg")
            isMask: true
            color: root.fgColor
        }
    }
}
