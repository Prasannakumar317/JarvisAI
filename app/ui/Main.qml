import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

ApplicationWindow {
    id: root
    visible: true
    width: 1360
    height: 860
    minimumWidth: 760
    minimumHeight: 550
    title: "J.A.R.V.I.S."
    color: "#050b14"
    Material.theme: Material.Dark
    Material.accent: "#00d9ff"

    property var pages: ["Overview", "Conversation", "System Monitor", "Processes", "Automation", "Vision",
        "Files", "Productivity", "Memory", "Notifications", "Activity", "Permissions", "Settings"]
    property var symbols: ["◈", "◌", "⌁", "▤", "◇", "◎", "▱", "◷", "▧", "◉", "≡", "⊙", "⚙"]
    property int page: 0
    property date clock: new Date()
    property var metrics: backend.metrics
    readonly property bool ready: ["Idle", "Error", "Sleeping"].includes(backend.state)
    property var pageComponents: [dashboard, conversationPage, monitorPage, processesPage,
        workflowPage, visionPage, filesPage, productivityPage, memoryPage, notificationsPage,
        activityPage, permissionsPage, settingsPage]
    readonly property color ink: "#e8f7ff"
    readonly property color muted: "#a3b8cd"
    readonly property color cyan: "#00d9ff"

    function percent(value) { return value === null || value === undefined ? "Unavailable" : Number(value).toFixed(0) + "%" }
    function bytes(value) {
        if (value === undefined || value === null) return "Unavailable"
        if (value < 1024) return Math.round(value) + " B"
        if (value < 1048576) return (value / 1024).toFixed(1) + " KiB"
        if (value < 1073741824) return (value / 1048576).toFixed(1) + " MiB"
        return (value / 1073741824).toFixed(1) + " GiB"
    }
    function date(value) { return value ? Qt.formatDateTime(new Date(value * 1000), "MMM d, hh:mm AP") : "" }

    onClosing: function(close) {
        if (trayAvailable) {
            close.accepted = false
            hide()
        }
    }
    onVisibilityChanged: function(visibility) { if (visibility === Window.Minimized && trayAvailable) hide() }
    Connections {
        target: backend
        function onShowWindow() { root.showNormal(); root.raise(); root.requestActivate() }
        function onNavigate(index) { root.page = index }
        function onConfirmationChanged() {
            if (backend.approval.length) approvalDialog.open()
            else approvalDialog.close()
        }
        function onShowWidget() { compact.show(); compact.raise(); compact.requestActivate() }
    }
    Timer { interval: 1000; repeat: true; running: root.visible; onTriggered: root.clock = new Date() }

    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: root.width > 940 ? 206 : 70
            color: "#0a1422"
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: "#203249" }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 3
                RowLayout {
                    Layout.topMargin: 8
                    Layout.bottomMargin: 14
                    Layout.leftMargin: 4
                    Image { source: "../assets/jarvis.svg"; Layout.preferredWidth: 36; Layout.preferredHeight: 36 }
                    Text { visible: root.width > 940; text: backend.settings.assistantName; color: root.ink; font.bold: true; font.pixelSize: 19 }
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 3
                    model: root.pages
                    delegate: ItemDelegate {
                        required property int index
                        required property string modelData
                        width: ListView.view.width
                        height: 40
                        hoverEnabled: true
                        onClicked: root.page = index
                        ToolTip.visible: hovered && root.width <= 940
                        ToolTip.text: modelData
                        background: Rectangle {
                            radius: 8
                            color: root.page === index ? "#13304a" : parent.hovered ? "#112336" : "transparent"
                            border.color: root.page === index ? "#23607a" : "transparent"
                        }
                        contentItem: RowLayout {
                            Text { text: root.symbols[index]; color: root.page === index ? root.cyan : root.muted; font.pixelSize: 17; Layout.preferredWidth: 23 }
                            Text { visible: root.width > 940; text: modelData; color: root.page === index ? root.ink : root.muted; font.pixelSize: 13; Layout.fillWidth: true }
                        }
                    }
                }
                Button { text: root.width > 940 ? "Compact assistant" : "↗"; Layout.fillWidth: true; onClicked: backend.showWidget() }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 62
                color: "#0b1625"
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 26
                    anchors.rightMargin: 26
                    Text { text: root.pages[root.page]; font.pixelSize: 18; font.bold: true; color: root.ink; Layout.fillWidth: true }
                    Rectangle { width: 7; height: 7; radius: 4; color: backend.state === "Error" ? "#ff5263" : "#00e5a0" }
                    Text { text: backend.state; color: root.muted; font.pixelSize: 13 }
                    Text { text: Qt.formatTime(root.clock, "hh:mm AP"); color: root.muted; font.pixelSize: 13; Layout.leftMargin: 15 }
                    Button { text: backend.state === "Sleeping" ? "Resume" : "Stop"; onClicked: backend.state === "Sleeping" ? backend.resume() : backend.stop() }
                }
            }
            ScrollView {
                id: scroll
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: scroll.availableWidth - 48
                    x: 24
                    y: 22
                    spacing: 16
                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: root.pageComponents[root.page]
                    }
                    Item { Layout.preferredHeight: 25 }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: statusText.implicitHeight + 20
                color: "#0b1625"
                Text {
                    id: statusText
                    anchors.verticalCenter: parent.verticalCenter
                    x: 24
                    width: parent.width - 48
                    text: backend.message
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    maximumLineCount: 3
                    wrapMode: Text.Wrap
                    color: backend.state === "Error" ? "#ff8793" : root.muted
                }
            }
        }
    }

    Dialog {
        id: approvalDialog
        anchors.centerIn: parent
        width: Math.min(root.width - 80, 550)
        title: "Approve action?"
        modal: true
        standardButtons: Dialog.Yes | Dialog.No
        onAccepted: backend.answer(true)
        onRejected: backend.answer(false)
        contentItem: Text {
            color: root.ink
            text: backend.approval
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            padding: 12
        }
    }

    component Metric: Panel {
        property string value
        property string detail
        property var usage: null
        Layout.fillWidth: true
        Layout.fillHeight: true
        Text { text: parent.parent.value; color: root.ink; font.pixelSize: 25; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
        ProgressBar { Layout.fillWidth: true; from: 0; to: 100; value: parent.parent.usage || 0; visible: parent.parent.usage !== null && parent.parent.usage !== undefined }
        Text { text: parent.parent.detail; color: root.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }

    Component {
        id: dashboard
        ColumnLayout {
            spacing: 16
            Text { text: Qt.formatDate(root.clock, "dddd, MMMM d, yyyy"); color: root.cyan; font.pixelSize: 13 }
            Text { text: "Welcome, " + backend.settings.displayName; color: root.ink; font.pixelSize: 34; font.bold: true }
            Panel {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 24
                    Reactor { Layout.preferredWidth: 190; Layout.preferredHeight: 190; stateName: backend.state; level: backend.level; reduced: backend.settings.reducedMotion || backend.settings.lowResource || !root.visible }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Text { text: backend.settings.assistantName; color: root.ink; font.pixelSize: 26; font.bold: true }
                        Text { text: backend.settings.offline ? "Local mode" : "Cloud access enabled"; color: root.muted }
                        Copy { text: "AI: " + backend.settings.provider + " / " + backend.settings.model; color: root.muted }
                        Waveform { Layout.fillWidth: true; Layout.preferredHeight: 26; samples: backend.wave }
                        Copy {
                            color: root.muted
                            text: root.metrics.error || ((backend.data.permissions || {}).microphone
                                  ? (backend.data.micStatus || "Checking microphone")
                                  : "Microphone permission is off")
                        }
                        Button { text: "Open conversation"; highlighted: true; onClicked: root.page = 1 }
                    }
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: root.width >= 1140 ? 4 : 2
                columnSpacing: 12
                rowSpacing: 12
                Metric { heading: "CPU"; value: root.percent(root.metrics.cpu); detail: (root.metrics.cores || []).length + " logical cores"; usage: root.metrics.cpu }
                Metric { heading: "MEMORY"; value: root.percent(root.metrics.ram); detail: root.bytes(root.metrics.ramUsed) + " in use"; usage: root.metrics.ram }
                Metric { heading: "STORAGE"; value: root.percent(root.metrics.disk); detail: root.bytes(root.metrics.diskFree) + " free"; usage: root.metrics.disk }
                Metric {
                    heading: "BATTERY"; value: root.percent(root.metrics.battery); usage: root.metrics.battery
                    detail: root.metrics.charging === true ? "External power connected" : root.metrics.charging === false ? "On battery" : "No battery telemetry reported"
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: root.width > 980 ? 2 : 1
                columnSpacing: 12
                rowSpacing: 12
                Panel {
                    heading: "SYSTEM HEALTH"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Text { text: root.metrics.health === undefined ? "Collecting samples" : root.metrics.health + " / 100"; color: root.ink; font.pixelSize: 24; font.bold: true }
                    Text { Layout.fillWidth: true; wrapMode: Text.Wrap; text: (root.metrics.factors || []).join("   ·   "); color: root.muted }
                    Text { text: "GPU " + root.percent(root.metrics.gpu) + "   ·   Uptime " + Math.floor((root.metrics.uptime || 0) / 60) + " min"; color: root.muted }
                    Text { text: "↓ " + root.bytes(root.metrics.download) + "/s   ↑ " + root.bytes(root.metrics.upload) + "/s"; color: root.muted }
                }
                Panel {
                    heading: "TOP PROCESSES"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Repeater {
                        model: (root.metrics.processes || []).slice(0, 3)
                        Text { required property var modelData; text: modelData.name + "   ·   " + root.percent(modelData.cpu) + " CPU   ·   " + root.bytes(modelData.ram); color: root.ink }
                    }
                    Copy {
                        text: root.metrics.windows == null ? "Active windows unavailable on this host"
                              : "Active apps: " + ([...new Set(root.metrics.windows.map(w => w.name))].slice(0, 5).join(", ") || "None")
                        color: root.muted
                    }
                    Button { text: "View processes"; onClicked: root.page = 3 }
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: root.width > 980 ? 2 : 1
                columnSpacing: 12
                rowSpacing: 12
                Panel {
                    heading: "RECENT COMMANDS"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Copy { visible: !(backend.data.activity || []).length; text: "No commands yet."; color: root.muted }
                    Repeater {
                        model: (backend.data.activity || []).slice(0, 3)
                        Copy { required property var modelData; text: modelData.name + " · " + modelData.result }
                    }
                }
                Panel {
                    heading: "UPCOMING REMINDERS"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    property var upcoming: (backend.data.tasks || []).filter(t => t.due && !t.done).slice(0, 3)
                    Copy { visible: !parent.parent.upcoming.length; text: "No upcoming reminders."; color: root.muted }
                    Repeater {
                        model: parent.parent.upcoming
                        Copy { required property var modelData; text: root.date(modelData.due) + " · " + modelData.title }
                    }
                }
            }
        }
    }

    component Copy: Text {
        Layout.fillWidth: true
        color: root.ink
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
        font.pixelSize: 14
    }

    component Entry: TextField {
        Layout.fillWidth: true
        selectByMouse: true
    }

    component Setting: RowLayout {
        property string field
        property string caption
        property bool numeric: false
        Layout.fillWidth: true
        Copy { text: parent.caption; Layout.preferredWidth: 180 }
        Entry {
            text: String(backend.settings[parent.field])
            onEditingFinished: backend.updateSetting(parent.field, parent.numeric ? Number(text) : text)
        }
    }

    component Toggle: Switch {
        property string field
        checked: backend.settings[field] === true
        onToggled: backend.updateSetting(field, checked)
    }

    Component {
        id: conversationPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "ASSISTANT"
                RowLayout {
                    Layout.fillWidth: true
                    Reactor { Layout.preferredWidth: 108; Layout.preferredHeight: 108; level: backend.level; stateName: backend.state; reduced: backend.settings.reducedMotion || backend.settings.lowResource || !root.visible }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Copy { text: backend.state; font.pixelSize: 22 }
                        Copy { text: backend.data.micStatus || "Checking microphone"; color: root.muted }
                        Waveform { Layout.fillWidth: true; Layout.preferredHeight: 32; samples: backend.wave }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: prompt; placeholderText: "Ask a question or enter a command"; onAccepted: sendButton.clicked() }
                    Button { id: sendButton; text: "Send"; highlighted: true; enabled: prompt.text.trim() !== "" && root.ready; onClicked: { backend.send(prompt.text); prompt.clear() } }
                    Button { text: "Speak"; enabled: root.ready; onClicked: backend.listen() }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "CONVERSATION"
                Copy { visible: !(backend.data.messages || []).length; text: "Try “Show system status” or “Remind me to stretch in 20 minutes”."; color: root.muted }
                Repeater {
                    model: (backend.data.messages || []).slice().reverse()
                    delegate: ColumnLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        Copy { text: modelData.role; color: root.cyan; font.weight: Font.DemiBold }
                        Copy { text: modelData.text }
                    }
                }
            }
        }
    }

    Component {
        id: monitorPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "RECORDED PERFORMANCE"
                RowLayout {
                    ComboBox { id: range; model: ["Last hour", "Last 24 hours", "Last 7 days", "Last 30 days"] }
                    Button { text: "Open interactive chart"; onClicked: backend.showGraph([1, 24, 168, 720][range.currentIndex]) }
                }
                Copy { text: "Samples are stored once per minute. Drag to pan and scroll to zoom."; color: root.muted }
            }
            Panel {
                Layout.fillWidth: true
                heading: "LIVE HARDWARE"
                Repeater {
                    model: [
                        "CPU: " + root.percent(root.metrics.cpu) + " · Frequency: " + (root.metrics.frequency == null ? "Unavailable" : Math.round(root.metrics.frequency) + " MHz"),
                        "Physical RAM: " + root.bytes(root.metrics.ramUsed) + " / " + root.bytes(root.metrics.ramTotal) + " · Swap: " + root.percent(root.metrics.swap),
                        "Disk read " + root.bytes(root.metrics.diskRead) + "/s · Write " + root.bytes(root.metrics.diskWrite) + "/s",
                        "Network download " + root.bytes(root.metrics.download) + "/s · Upload " + root.bytes(root.metrics.upload) + "/s",
                        "GPU: " + (root.metrics.gpu == null ? "Unavailable · no compatible NVIDIA NVML device" : root.percent(root.metrics.gpu) + " · VRAM: " + root.bytes(root.metrics.vram)),
                        "Temperature: " + (root.metrics.temperature == null ? "Unavailable · no supported sensor reported" : root.metrics.temperature.toFixed(1) + " °C"),
                        "Assistant process: " + root.percent(root.metrics.agentCpu) + " CPU · " + root.bytes(root.metrics.agentRam) + " RAM"
                    ]
                    Copy { required property string modelData; text: modelData }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "PER-CORE UTILIZATION"
                GridLayout {
                    Layout.fillWidth: true
                    columns: root.width > 1000 ? 4 : 2
                    Repeater {
                        model: root.metrics.cores || []
                        delegate: RowLayout {
                            required property int index
                            required property real modelData
                            Layout.fillWidth: true
                            Label { text: index + 1; color: root.muted }
                            ProgressBar { Layout.fillWidth: true; value: modelData / 100 }
                            Label { text: root.percent(modelData) }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: processesPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "WINDOWS APPLICATIONS"
                Component.onCompleted: backend.loadApps()
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: apps; model: backend.data.apps || []; Layout.fillWidth: true }
                    Button { text: "Refresh"; onClicked: backend.loadApps() }
                    Button { text: "Launch"; enabled: apps.currentIndex >= 0 && root.ready; onClicked: backend.launchApp(apps.currentText) }
                }
                Copy { visible: !apps.count; text: "No compatible Windows application shortcuts found."; color: root.muted }
            }
            Panel {
                heading: "RUNNING PROCESSES"
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: filter; placeholderText: "Search by process name or PID" }
                    ComboBox { id: order; model: ["CPU", "RAM", "Name", "PID"] }
                }
                ListView {
                    id: processes
                    Layout.fillWidth: true
                    Layout.preferredHeight: 385
                    clip: true
                    spacing: 2
                    model: {
                        let term = filter.text.toLowerCase()
                        let rows = (root.metrics.processes || []).filter(p => (p.name || "").toLowerCase().includes(term) || String(p.pid).includes(term))
                        let method = order.currentText
                        return rows.sort((a,b) => method === "RAM" ? (b.ram || 0) - (a.ram || 0)
                            : method === "Name" ? (a.name || "").localeCompare(b.name || "")
                            : method === "PID" ? a.pid - b.pid : b.cpu - a.cpu)
                    }
                    property var selected: null
                    ScrollBar.vertical: ScrollBar {}
                    delegate: ItemDelegate {
                        required property var modelData
                        width: processes.width
                        highlighted: processes.selected && processes.selected.pid === modelData.pid && processes.selected.create_time === modelData.create_time
                        text: (modelData.name || "Unavailable") + "   ·   PID " + modelData.pid + "   ·   " + root.percent(modelData.cpu) + " CPU   ·   " + root.bytes(modelData.ram) + "   ·   " + (modelData.status || "Unavailable")
                        onClicked: processes.selected = modelData
                    }
                }
                Copy { text: processes.selected ? processes.selected.exe || "Executable location unavailable" : "Select a process to inspect its window."; color: root.muted }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: ["Focus", "Minimize", "Maximize", "Close"]
                        Button {
                            required property string modelData
                            text: modelData
                            enabled: processes.selected && processes.selected.create_time > 0 && root.ready
                            onClicked: backend.tool("window", {pid: processes.selected.pid, created: processes.selected.create_time, operation: modelData.toLowerCase()})
                        }
                    }
                    Button {
                        text: "Explain resource usage"; enabled: processes.selected !== null && root.ready
                        onClicked: {
                            let p = processes.selected
                            backend.send("Explain typical resource usage for " + p.name + ", currently at " + root.percent(p.cpu) + " CPU and " + root.bytes(p.ram) + " memory.")
                            root.page = 1
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    visible: processes.selected && (processes.selected.name || "").toLowerCase() === "notepad.exe"
                    Entry { id: noteText; placeholderText: "Text to enter into the selected empty Notepad document" }
                    Button {
                        text: "Enter text"; enabled: visible && noteText.text.trim() !== "" && root.ready
                        onClicked: backend.tool("type_note", {pid: processes.selected.pid, created: processes.selected.create_time, text: noteText.text})
                    }
                }
            }
        }
    }

    Component {
        id: workflowPage
        ColumnLayout {
            id: studio
            property var steps: []
            Panel {
                Layout.fillWidth: true
                heading: "WORKFLOWS"
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: existing; Layout.fillWidth: true; model: Object.keys(backend.data.workflows || {}) }
                    Button {
                        text: "Edit"; enabled: existing.currentIndex >= 0
                        onClicked: {
                            let workflow = backend.data.workflows[existing.currentText]
                            flowName.text = workflow.name
                            phrase.text = workflow.voice
                            interval.text = String(workflow.every_minutes)
                            processName.text = workflow.process
                            trigger.text = workflow.trigger ? JSON.stringify(workflow.trigger) : ""
                            studio.steps = workflow.steps.slice()
                        }
                    }
                    Button { text: "Preview"; enabled: existing.currentIndex >= 0; onClicked: backend.runWorkflow(existing.currentText, true) }
                    Button { text: "Run"; highlighted: true; enabled: existing.currentIndex >= 0 && root.ready; onClicked: backend.runWorkflow(existing.currentText, false) }
                    Button { text: "Delete"; enabled: existing.currentIndex >= 0; onClicked: backend.deleteWorkflow(existing.currentText) }
                }
                Copy { visible: text !== ""; text: backend.data.workflowPreview || ""; color: root.muted }
            }
            Panel {
                Layout.fillWidth: true
                heading: "WORKFLOW EDITOR"
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: flowName; placeholderText: "Workflow name" }
                    ComboBox { id: starter; model: ["Study Mode", "Coding Mode", "Meeting Mode", "Gaming Mode"] }
                    Button {
                        text: "Use template"
                        onClicked: {
                            flowName.text = starter.currentText
                            phrase.text = "Start " + starter.currentText.toLowerCase()
                            interval.text = "0"
                            processName.clear()
                            trigger.clear()
                            let actions = []
                            if (starter.currentIndex === 1)
                                actions.push({tool:"open_app", arguments:{name:"VS Code"}, delay:0})
                            if (starter.currentIndex < 2)
                                actions.push({tool:"focus_timer", arguments:{title:starter.currentText, minutes:starter.currentIndex === 0 ? 25 : 50}, delay:0})
                            if (starter.currentIndex === 2)
                                actions.push({tool:"notification", arguments:{text:"Review your upcoming meetings."}, delay:0})
                            actions.push({tool:starter.currentIndex === 3 ? "system_status" : "daily_briefing", arguments:{}, delay:0})
                            studio.steps = actions
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: phrase; placeholderText: "Exact spoken trigger (optional)" }
                    Entry { id: interval; text: "0"; placeholderText: "Repeat every N minutes" }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: processName; placeholderText: "Process-name trigger (optional)" }
                    Entry { id: trigger; placeholderText: 'Threshold JSON, e.g. {"metric":"cpu","comparison":"above","value":80}' }
                }
                Repeater {
                    model: studio.steps
                    RowLayout {
                        required property int index
                        required property var modelData
                        Layout.fillWidth: true
                        Copy { text: (index + 1) + ".  " + (modelData.tool || "Wait") + "  " + JSON.stringify(modelData.arguments) + "  ·  " + modelData.delay + " s delay" }
                        Button { text: "↑"; enabled: index > 0; onClicked: { let copy = studio.steps.slice(); copy.splice(index-1, 0, copy.splice(index, 1)[0]); studio.steps = copy } }
                        Button { text: "Remove"; onClicked: { let copy = studio.steps.slice(); copy.splice(index, 1); studio.steps = copy } }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: action; model: ["Delay only"].concat(backend.data.toolNames || []) }
                    Entry { id: argumentsField; placeholderText: 'Arguments JSON, e.g. {"name":"notepad"}' }
                    Entry { id: delay; Layout.preferredWidth: 92; placeholderText: "Delay (s)" }
                }
                Entry { id: condition; placeholderText: "Optional step condition JSON, using the threshold format above" }
                RowLayout {
                    Layout.fillWidth: true
                    Button {
                        text: "Add step"
                        onClicked: {
                            try {
                                studio.steps = studio.steps.concat([{
                                    tool: action.currentIndex === 0 ? "" : action.currentText,
                                    arguments: JSON.parse(argumentsField.text || "{}"), delay: Number(delay.text || 0),
                                    condition: condition.text.trim() ? JSON.parse(condition.text) : null
                                }])
                                workflowError.text = ""
                            } catch (e) { workflowError.text = "Enter valid JSON arguments and condition." }
                        }
                    }
                    Button {
                        text: "Save workflow"; highlighted: true
                        onClicked: {
                            try {
                                backend.saveWorkflow(JSON.stringify({name: flowName.text, voice: phrase.text,
                                    every_minutes: Number(interval.text || 0), process: processName.text,
                                    trigger: trigger.text.trim() ? JSON.parse(trigger.text) : null, steps: studio.steps}))
                                workflowError.text = ""
                            } catch (e) { workflowError.text = "Enter a valid threshold JSON object." }
                        }
                    }
                }
                Copy { id: workflowError; visible: text !== ""; color: "#ff8793" }
            }
            Panel {
                Layout.fillWidth: true
                heading: "RECENT RUNS"
                Repeater {
                    model: backend.data.workflowRuns || []
                    Copy { required property var modelData; text: root.date(modelData.ts) + " · " + modelData.name + " · " + modelData.result }
                }
            }
        }
    }

    Component {
        id: visionPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "CAPTURE SOURCE"
                Component.onCompleted: backend.listWindows()
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: windowChoice; Layout.fillWidth: true; model: backend.data.windows || []; textRole: "title"; valueRole: "hwnd" }
                    Button { text: "Refresh windows"; onClicked: backend.listWindows() }
                    Button { text: "Capture window"; enabled: windowChoice.currentIndex >= 0 && root.ready; onClicked: backend.captureImage(String(windowChoice.currentValue), "") }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: region; placeholderText: "Screen area in pixels: x, y, width, height" }
                    Button { text: "Capture area"; enabled: region.text !== "" && root.ready; onClicked: backend.captureImage("", region.text) }
                }
                Copy { text: "Capture reads visible pixels. Review the image for private information before sharing it."; color: root.muted }
            }
            Panel {
                Layout.fillWidth: true
                visible: backend.preview !== ""
                heading: "CAPTURE IN MEMORY"
                Image { Layout.fillWidth: true; Layout.preferredHeight: 325; source: backend.preview; fillMode: Image.PreserveAspectFit; cache: false }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: mask; placeholderText: "Redaction in capture pixels: x, y, width, height" }
                    Button { text: "Preview mask"; onClicked: backend.previewRedaction(mask.text) }
                }
                Entry { id: question; placeholderText: "What should the model explain?" }
                RowLayout {
                    Button { text: "Analyze capture"; highlighted: true; enabled: root.ready; onClicked: backend.analyzeCapture(question.text, mask.text) }
                    Button { text: "Save PNG"; onClicked: backend.saveCapture(mask.text) }
                    Button { text: "Discard"; onClicked: { backend.clearCapture(); mask.clear() } }
                }
            }
        }
    }

    Component {
        id: filesPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "SEARCH APPROVED FOLDERS"
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: folder; Layout.fillWidth: true; model: (backend.data.permissions || {}).folders || [] }
                    Button { text: "Approve folder"; onClicked: backend.approveFolder() }
                }
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: searchMode; model: ["Name", "Extension", "Recent", "Content", "Large", "Duplicates"] }
                    Entry { id: query; placeholderText: searchMode.currentText === "Recent" ? "Number of days" : "Search term" }
                    Button { text: "Scan"; enabled: folder.currentIndex >= 0 && root.ready; onClicked: backend.scanFiles(folder.currentText, query.text, searchMode.currentText.toLowerCase()) }
                }
                TextArea { Layout.fillWidth: true; readOnly: true; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; text: backend.data.fileResult || ""; visible: text !== ""; selectByMouse: true }
            }
            Panel {
                Layout.fillWidth: true
                heading: "SELECTED FILE OR FOLDER"
                Entry { id: source; placeholderText: "Absolute source path" }
                Entry { id: destination; placeholderText: "Absolute destination path for changes" }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Button { text: "Open"; enabled: source.text !== "" && root.ready; onClicked: backend.tool("open_path", {path: source.text}) }
                    Button { text: "Summarize"; enabled: source.text !== "" && root.ready; onClicked: backend.summarizeFile(source.text) }
                    Repeater {
                        model: ["Mkdir", "Copy", "Move", "Rename", "Recycle"]
                        Button {
                            required property string modelData
                            text: modelData === "Mkdir" ? "New folder" : modelData
                            enabled: root.ready && (modelData === "Mkdir" || source.text !== "") &&
                                     (modelData === "Recycle" || destination.text !== "")
                            onClicked: backend.tool("file_change", {operation: modelData.toLowerCase(), source: source.text, destination: destination.text})
                        }
                    }
                }
            }
        }
    }

    Component {
        id: productivityPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "NEW PRODUCTIVITY ITEM"
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: kind; model: ["Task", "Note", "Reminder", "Alarm", "Pomodoro", "Study", "Coding", "Meeting"] }
                    Entry { id: itemTitle; placeholderText: "Title or note" }
                    Entry { id: minutes; text: kind.currentText === "Pomodoro" ? "25" : "5"; Layout.maximumWidth: 92; visible: kind.currentIndex >= 2; placeholderText: "Minutes" }
                    Button { text: "Add"; highlighted: true; enabled: itemTitle.text.trim() !== ""; onClicked: { backend.addTask(kind.currentText, itemTitle.text, Number(minutes.text)); itemTitle.clear() } }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "LOCAL AGENDA"
                Button { text: "Daily briefing"; enabled: root.ready; onClicked: { backend.send("Daily briefing"); root.page = 1 } }
                Repeater {
                    model: backend.data.tasks || []
                    RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        Copy { text: (modelData.done ? "✓  " : "") + modelData.kind + " · " + modelData.title + (modelData.due ? " · " + root.date(modelData.due) : "") }
                        Button { text: "Done"; visible: !modelData.done; onClicked: backend.completeTask(modelData.id) }
                        Button { text: "Delete"; onClicked: backend.deleteTask(modelData.id) }
                    }
                }
            }
        }
    }

    Component {
        id: memoryPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "LOCAL PREFERENCES"
                Entry { id: memoryKey; placeholderText: "Label" }
                Entry { id: memoryValue; placeholderText: "Preference" }
                RowLayout {
                    Button { text: "Save"; highlighted: true; enabled: memoryKey.text.trim() !== "" && memoryValue.text.trim() !== ""; onClicked: backend.saveMemory(memoryKey.text, memoryValue.text) }
                    Button { text: "Export JSON"; onClicked: backend.exportMemory() }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "SAVED MEMORIES"
                Repeater {
                    model: Object.keys(backend.data.memories || {})
                    RowLayout {
                        required property string modelData
                        Layout.fillWidth: true
                        Copy { text: modelData + " · " + backend.data.memories[modelData] }
                        Button { text: "Edit"; onClicked: { memoryKey.text = modelData; memoryValue.text = backend.data.memories[modelData] } }
                        Button { text: "Delete"; onClicked: backend.saveMemory(modelData, "") }
                    }
                }
            }
        }
    }

    Component {
        id: notificationsPage
        Panel {
            Layout.fillWidth: true
            heading: "SYSTEM AND REMINDER NOTIFICATIONS"
            Button { text: "Mark all read"; onClicked: backend.readNotifications() }
            Copy { visible: !(backend.data.notifications || []).length; text: "No notifications yet."; color: root.muted }
            Repeater {
                model: backend.data.notifications || []
                Copy { required property var modelData; text: (modelData.read ? "" : "●  ") + root.date(modelData.ts) + " · " + modelData.text }
            }
        }
    }

    Component {
        id: activityPage
        Panel {
            Layout.fillWidth: true
            heading: "COMMAND ACTIVITY"
            Copy { visible: !(backend.data.activity || []).length; text: "No commands recorded yet."; color: root.muted }
            Repeater {
                model: backend.data.activity || []
                Copy { required property var modelData; text: root.date(modelData.ts) + " · " + modelData.name + " · " + modelData.result }
            }
        }
    }

    Component {
        id: permissionsPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "CAPABILITIES"
                GridLayout {
                    columns: root.width > 1100 ? 2 : 1
                    Layout.fillWidth: true
                    Repeater {
                        model: [["microphone","Local microphone"], ["screen","Screen capture"], ["windows","Windows controls"],
                            ["files","File changes"], ["web","Web requests"], ["cloudAI","Cloud AI requests"],
                            ["cloudVoice","Send spoken replies to ElevenLabs"], ["scheduled","Automatic workflow triggers"]]
                        Switch {
                            required property var modelData
                            text: modelData[1]
                            checked: (backend.data.permissions || {})[modelData[0]] === true
                            onToggled: backend.permission(modelData[0], checked)
                        }
                    }
                }
                Copy { text: "Sensitive tools require approval in the main window. Ctrl+Alt+Esc stops pending automation on Windows."; color: root.muted }
            }
            Panel {
                Layout.fillWidth: true
                heading: "APPROVED FOLDERS & WEBSITES"
                Button { text: "Approve folder"; onClicked: backend.approveFolder() }
                Repeater {
                    model: (backend.data.permissions || {}).folders || []
                    RowLayout {
                        required property string modelData
                        Layout.fillWidth: true
                        Copy { text: modelData }
                        Button { text: "Revoke"; onClicked: backend.revokeFolder(modelData) }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Entry { id: hosts; text: ((backend.data.permissions || {}).websites || ["duckduckgo.com"]).join(", ") }
                    Button { text: "Save hostnames"; onClicked: backend.setWebsites(hosts.text) }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "WINDOWS CONTROLS"
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: ["Display", "Sound", "Power", "Network"]
                        Button { required property string modelData; text: modelData; onClicked: backend.tool("windows_settings", {section: modelData.toLowerCase()}) }
                    }
                    Button { text: "Mute"; onClicked: backend.tool("mute", {muted: true}) }
                    Button { text: "Unmute"; onClicked: backend.tool("mute", {muted: false}) }
                    Button { text: "Lock PC"; onClicked: backend.tool("lock", {}) }
                }
                RowLayout {
                    SpinBox { id: brightness; from: 0; to: 100; value: 70; editable: true }
                    Button { text: "Set brightness"; onClicked: backend.tool("brightness", {percent: brightness.value}) }
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Button { text: "Schedule shutdown in 60s"; onClicked: backend.tool("power", {operation: "shutdown", seconds: 60}) }
                    Button { text: "Schedule restart in 60s"; onClicked: backend.tool("power", {operation: "restart", seconds: 60}) }
                    Button { text: "Cancel Windows power timer"; onClicked: backend.tool("power", {operation: "cancel"}) }
                }
            }
        }
    }

    Component {
        id: settingsPage
        ColumnLayout {
            Panel {
                Layout.fillWidth: true
                heading: "PERSONALIZATION"
                Setting { caption: "Display name"; field: "displayName" }
                Setting { caption: "Assistant name"; field: "assistantName" }
                Setting { caption: "Compact assistant shortcut"; field: "hotkey" }
                Flow {
                    Layout.fillWidth: true
                    Toggle { text: "Reduced motion"; field: "reducedMotion" }
                    Toggle { text: "Low-resource mode"; field: "lowResource" }
                    Toggle { text: "Windows startup"; field: "startup" }
                    Toggle { text: "Tray notifications"; field: "notifications" }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "AI PROVIDER"
                Flow {
                    Layout.fillWidth: true
                    Toggle { text: "Offline mode"; field: "offline" }
                    ComboBox { model: ["ollama", "openai", "gemini"]; currentIndex: model.indexOf(backend.settings.provider); onActivated: backend.updateSetting("provider", currentText) }
                    Button { text: "Test provider"; enabled: root.ready; onClicked: backend.testProvider() }
                }
                Setting { caption: "Model name"; field: "model" }
                RowLayout {
                    Layout.fillWidth: true
                    visible: backend.settings.provider === "gemini"
                    Button { text: "List Gemini models"; enabled: root.ready; onClicked: backend.listGeminiModels() }
                    ComboBox {
                        Layout.fillWidth: true
                        model: backend.data.geminiModels || []
                        enabled: count > 0 && root.ready
                        currentIndex: model.indexOf(backend.settings.model)
                        displayText: currentIndex < 0 ? "Choose an available Gemini model" : currentText
                        onActivated: backend.updateSetting("model", currentText)
                    }
                }
                Button {
                    text: "Use suggested model"
                    visible: backend.settings.provider === "openai"
                    onClicked: backend.updateSetting("model", "gpt-4.1-mini")
                }
                Copy {
                    visible: backend.settings.provider === "openai"
                    text: "OpenAI needs an API key and internet access. API usage is billed separately."
                    color: root.muted
                }
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { id: credential; model: ["openai","gemini","elevenlabs"] }
                    Entry { id: secret; placeholderText: "API key"; echoMode: TextInput.Password }
                    Button { text: "Save to Windows Credential Manager"; enabled: secret.text !== ""; onClicked: { backend.saveKey(credential.currentText, secret.text); secret.clear() } }
                }
            }
            Panel {
                Layout.fillWidth: true
                heading: "VOICE"
                RowLayout {
                    Layout.fillWidth: true
                    ComboBox { model: ["auto","en","te","hi"]; currentIndex: model.indexOf(backend.settings.language); onActivated: backend.updateSetting("language", currentText) }
                    ComboBox { model: ["sapi","elevenlabs"]; currentIndex: model.indexOf(backend.settings.voiceProvider); onActivated: backend.updateSetting("voiceProvider", currentText) }
                    Toggle { text: "Silent"; field: "silent" }
                    Button { text: "Refresh microphones"; onClicked: backend.probeMicrophones() }
                }
                Copy { text: backend.data.micStatus || "Checking microphone"; color: root.muted }
                ComboBox {
                    Layout.fillWidth: true
                    model: [{id: -1, name: "Default microphone"}].concat(backend.data.microphones || [])
                    textRole: "name"
                    valueRole: "id"
                    currentIndex: Math.max(0, indexOfValue(backend.settings.micDevice))
                    onActivated: backend.updateSetting("micDevice", currentValue)
                }
                Setting { caption: "Voice name or ID"; field: "voice" }
                Setting { caption: "SAPI speed (−10 to 10)"; field: "voiceSpeed"; numeric: true }
                Setting { caption: "Voice volume"; field: "volume"; numeric: true }
                Setting { caption: "Local Whisper model path"; field: "whisperModel" }
                Button {
                    text: "Download voice model"
                    enabled: root.ready
                    onClicked: backend.installVoiceModel()
                }
                Copy {
                    text: "Download the base speech model once. Speech recognition then runs locally."
                    color: root.muted
                }
                Toggle { text: "Continuous wake-word detection"; field: "wakeEnabled" }
                Setting { caption: "Wake phrase label"; field: "wakePhrase" }
                Setting { caption: "Wake model (.onnx)"; field: "wakeModel" }
            }
            Panel {
                Layout.fillWidth: true
                heading: "MONITORING & STORAGE"
                Setting { caption: "Seconds between samples"; field: "monitorSeconds"; numeric: true }
                Setting { caption: "Telemetry retention (days)"; field: "retentionDays"; numeric: true }
                Setting { caption: "CPU alert threshold (%)"; field: "cpuThreshold"; numeric: true }
                Setting { caption: "Memory alert threshold (%)"; field: "ramThreshold"; numeric: true }
                Setting { caption: "Storage alert threshold (%)"; field: "diskThreshold"; numeric: true }
                Setting { caption: "Sustained alert window (minutes)"; field: "alertMinutes"; numeric: true }
                Button { text: "Back up local database"; onClicked: backend.backup() }
            }
        }
    }
    Window {
        id: compact
        width: 330
        height: 220
        title: root.title
        color: "#0b1625"
        flags: Qt.Tool | Qt.WindowStaysOnTopHint
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 18
            Text { text: backend.state; color: root.cyan; font.pixelSize: 20 }
            Text { text: backend.message; color: root.ink; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; textFormat: Text.PlainText }
            Entry { id: compactText; placeholderText: "Enter a command"; onAccepted: { if (root.ready) { backend.send(text); clear() } } }
            RowLayout {
                Button { text: "Speak"; enabled: root.ready; onClicked: backend.listen() }
                Button { text: "Dashboard"; onClicked: backend.showWindow() }
            }
        }
    }
}
