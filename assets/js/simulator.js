/**
 * Konomi Industrial Engine - Client-side Simulator
 *
 * Provides simulated tag values and state changes for demo purposes.
 * In production, this would connect to the actual backend API.
 */

class IndustrialSimulator {
    constructor() {
        this.tags = new Map();
        this.equipment = new Map();
        this.alarms = new Map();
        this.subscribers = new Map();
        this.running = false;
        this.tickRate = 1000; // 1 second

        this.init();
    }

    init() {
        // Initialize demo tags
        this.createTag('Plant1/Area1/Reactor1/Temperature/PV', {
            value: 45, min: 20, max: 150, unit: '°C', mode: 'sine',
            alarmHi: 100, alarmHiHi: 120
        });
        this.createTag('Plant1/Area1/Reactor1/Pressure/PV', {
            value: 2.5, min: 0, max: 10, unit: 'bar', mode: 'random'
        });
        this.createTag('Plant1/Area1/Reactor1/Level/PV', {
            value: 65, min: 0, max: 100, unit: '%', mode: 'ramp'
        });
        this.createTag('Plant1/Area1/Reactor1/Agitator/Speed/PV', {
            value: 120, min: 0, max: 200, unit: 'RPM', mode: 'static'
        });
        this.createTag('Plant1/Area1/Reactor1/Flow/PV', {
            value: 50, min: 0, max: 100, unit: 'L/min', mode: 'random'
        });

        this.createTag('Plant1/Area1/Tank1/Level/PV', {
            value: 75, min: 0, max: 100, unit: '%', mode: 'sine'
        });
        this.createTag('Plant1/Area1/Tank1/Temperature/PV', {
            value: 25, min: 15, max: 50, unit: '°C', mode: 'random'
        });

        this.createTag('Plant1/Area1/Pump1/Status', {
            value: true, mode: 'bool'
        });
        this.createTag('Plant1/Area1/Valve1/Position', {
            value: 85, min: 0, max: 100, unit: '%', mode: 'static'
        });

        // Initialize equipment
        this.createEquipment('Plant1/Area1/Reactor1', {
            name: 'Reactor 1',
            type: 'reactor',
            state: 'execute',
            mode: 'auto'
        });
        this.createEquipment('Plant1/Area1/Tank1', {
            name: 'Feed Tank',
            type: 'tank',
            state: 'idle',
            mode: 'auto'
        });
        this.createEquipment('Plant1/Area1/Pump1', {
            name: 'Transfer Pump',
            type: 'pump',
            state: 'execute',
            mode: 'auto'
        });
        this.createEquipment('Plant1/Area1/Valve1', {
            name: 'Inlet Valve',
            type: 'valve',
            state: 'execute',
            mode: 'auto'
        });

        // Initialize alarms
        this.createAlarm('ALM001', {
            tag: 'Plant1/Area1/Reactor1/Temperature/PV',
            type: 'HI',
            priority: 2,
            setpoint: 100,
            message: 'Reactor temperature high',
            state: 'normal'
        });
        this.createAlarm('ALM002', {
            tag: 'Plant1/Area1/Tank1/Level/PV',
            type: 'LOLO',
            priority: 1,
            setpoint: 10,
            message: 'Feed tank level critical low',
            state: 'normal'
        });

        // Start simulation
        this.start();
    }

    createTag(path, config) {
        this.tags.set(path, {
            path,
            value: config.value,
            min: config.min || 0,
            max: config.max || 100,
            unit: config.unit || '',
            mode: config.mode || 'static',
            quality: 'good',
            timestamp: new Date(),
            alarmHi: config.alarmHi,
            alarmHiHi: config.alarmHiHi,
            alarmLo: config.alarmLo,
            alarmLoLo: config.alarmLoLo,
            phase: Math.random() * Math.PI * 2
        });
    }

    createEquipment(path, config) {
        this.equipment.set(path, {
            path,
            name: config.name,
            type: config.type,
            state: config.state,
            mode: config.mode
        });
    }

    createAlarm(id, config) {
        this.alarms.set(id, {
            id,
            tag: config.tag,
            type: config.type,
            priority: config.priority,
            setpoint: config.setpoint,
            message: config.message,
            state: config.state,
            timestamp: null,
            ackTime: null,
            ackUser: null
        });
    }

    start() {
        this.running = true;
        this.tick();
    }

    stop() {
        this.running = false;
    }

    tick() {
        if (!this.running) return;

        const now = new Date();

        // Update tag values
        this.tags.forEach((tag, path) => {
            const oldValue = tag.value;

            switch (tag.mode) {
                case 'sine':
                    tag.phase += 0.1;
                    const amplitude = (tag.max - tag.min) / 2;
                    const center = (tag.max + tag.min) / 2;
                    tag.value = center + amplitude * Math.sin(tag.phase);
                    break;

                case 'ramp':
                    tag.value += (tag.max - tag.min) / 60; // 60 second cycle
                    if (tag.value > tag.max) tag.value = tag.min;
                    break;

                case 'random':
                    const noise = (Math.random() - 0.5) * (tag.max - tag.min) * 0.05;
                    tag.value = Math.max(tag.min, Math.min(tag.max, tag.value + noise));
                    break;

                case 'bool':
                    // Occasionally toggle
                    if (Math.random() < 0.02) {
                        tag.value = !tag.value;
                    }
                    break;
            }

            tag.timestamp = now;

            // Check alarms
            this.checkAlarms(tag);

            // Notify subscribers
            if (tag.value !== oldValue) {
                this.notify(path, tag);
            }
        });

        setTimeout(() => this.tick(), this.tickRate);
    }

    checkAlarms(tag) {
        this.alarms.forEach((alarm) => {
            if (alarm.tag !== tag.path) return;

            let inAlarm = false;

            if (alarm.type === 'HI' && tag.value >= alarm.setpoint) inAlarm = true;
            if (alarm.type === 'HIHI' && tag.value >= alarm.setpoint) inAlarm = true;
            if (alarm.type === 'LO' && tag.value <= alarm.setpoint) inAlarm = true;
            if (alarm.type === 'LOLO' && tag.value <= alarm.setpoint) inAlarm = true;

            if (inAlarm && alarm.state === 'normal') {
                alarm.state = 'unack';
                alarm.timestamp = new Date();
                this.notify('alarms', { type: 'activated', alarm });
            } else if (!inAlarm && alarm.state !== 'normal') {
                if (alarm.state === 'unack') {
                    alarm.state = 'rtn_unack';
                } else {
                    alarm.state = 'normal';
                }
                this.notify('alarms', { type: 'cleared', alarm });
            }
        });
    }

    // Public API
    getTag(path) {
        return this.tags.get(path);
    }

    getAllTags() {
        return Array.from(this.tags.values());
    }

    setTag(path, value) {
        const tag = this.tags.get(path);
        if (tag) {
            tag.value = value;
            tag.mode = 'static'; // Stop simulation
            tag.timestamp = new Date();
            this.notify(path, tag);
        }
    }

    getEquipment(path) {
        return this.equipment.get(path);
    }

    getAllEquipment() {
        return Array.from(this.equipment.values());
    }

    executeCommand(path, command) {
        const eq = this.equipment.get(path);
        if (!eq) return false;

        const transitions = {
            'stopped': { 'reset': 'resetting' },
            'resetting': {},
            'idle': { 'start': 'starting', 'stop': 'stopped' },
            'starting': {},
            'execute': { 'hold': 'holding', 'stop': 'stopping', 'complete': 'completing' },
            'completing': {},
            'complete': { 'reset': 'resetting' },
            'holding': {},
            'held': { 'unhold': 'unholding', 'stop': 'stopping', 'abort': 'aborting' },
            'unholding': {},
            'stopping': {},
            'aborting': {},
            'aborted': { 'clear': 'clearing' },
            'clearing': {}
        };

        const allowed = transitions[eq.state] || {};
        if (allowed[command]) {
            eq.state = allowed[command];
            this.notify(`equipment:${path}`, eq);

            // Auto-complete acting states
            setTimeout(() => {
                const completions = {
                    'resetting': 'idle',
                    'starting': 'execute',
                    'completing': 'complete',
                    'holding': 'held',
                    'unholding': 'execute',
                    'stopping': 'stopped',
                    'aborting': 'aborted',
                    'clearing': 'stopped'
                };
                if (completions[eq.state]) {
                    eq.state = completions[eq.state];
                    this.notify(`equipment:${path}`, eq);
                }
            }, 2000);

            return true;
        }
        return false;
    }

    getAlarm(id) {
        return this.alarms.get(id);
    }

    getActiveAlarms() {
        return Array.from(this.alarms.values()).filter(a => a.state !== 'normal');
    }

    acknowledgeAlarm(id, user = 'operator') {
        const alarm = this.alarms.get(id);
        if (alarm && alarm.state === 'unack') {
            alarm.state = 'ack';
            alarm.ackTime = new Date();
            alarm.ackUser = user;
            this.notify('alarms', { type: 'acknowledged', alarm });
            return true;
        }
        if (alarm && alarm.state === 'rtn_unack') {
            alarm.state = 'normal';
            alarm.ackTime = new Date();
            alarm.ackUser = user;
            this.notify('alarms', { type: 'acknowledged', alarm });
            return true;
        }
        return false;
    }

    subscribe(topic, callback) {
        if (!this.subscribers.has(topic)) {
            this.subscribers.set(topic, new Set());
        }
        this.subscribers.get(topic).add(callback);

        return () => {
            this.subscribers.get(topic)?.delete(callback);
        };
    }

    notify(topic, data) {
        this.subscribers.get(topic)?.forEach(cb => {
            try {
                cb(data);
            } catch (e) {
                console.error('Subscriber error:', e);
            }
        });

        // Also notify wildcard subscribers
        this.subscribers.get('*')?.forEach(cb => {
            try {
                cb({ topic, data });
            } catch (e) {
                console.error('Subscriber error:', e);
            }
        });
    }

    // History simulation (last 100 points)
    getHistory(path, minutes = 10) {
        const tag = this.tags.get(path);
        if (!tag) return [];

        const now = Date.now();
        const points = [];
        const interval = (minutes * 60 * 1000) / 100;

        for (let i = 100; i >= 0; i--) {
            const t = now - (i * interval);
            let value;

            switch (tag.mode) {
                case 'sine':
                    const phase = tag.phase - (i * 0.1);
                    const amplitude = (tag.max - tag.min) / 2;
                    const center = (tag.max + tag.min) / 2;
                    value = center + amplitude * Math.sin(phase);
                    break;
                default:
                    value = tag.value + (Math.random() - 0.5) * (tag.max - tag.min) * 0.1;
            }

            points.push({
                timestamp: new Date(t),
                value: Math.max(tag.min, Math.min(tag.max, value))
            });
        }

        return points;
    }
}

// Global instance
window.simulator = new IndustrialSimulator();

// Utility functions
function formatValue(value, decimals = 2) {
    if (typeof value === 'boolean') return value ? 'ON' : 'OFF';
    if (typeof value === 'number') return value.toFixed(decimals);
    return String(value);
}

function formatTimestamp(date) {
    if (!date) return '--:--:--';
    return date.toLocaleTimeString();
}

function formatDateTime(date) {
    if (!date) return '----';
    return date.toLocaleString();
}

// Auto-update elements with data-tag attribute
function initTagBindings() {
    document.querySelectorAll('[data-tag]').forEach(el => {
        const path = el.dataset.tag;
        const property = el.dataset.property || 'value';
        const format = el.dataset.format || '%.2f';

        const update = () => {
            const tag = window.simulator.getTag(path);
            if (tag) {
                let displayValue;
                if (property === 'value') {
                    displayValue = formatValue(tag.value);
                } else {
                    displayValue = tag[property];
                }
                el.textContent = displayValue;

                // Update quality indicator if present
                const qualityEl = el.parentElement?.querySelector('.quality-indicator');
                if (qualityEl) {
                    qualityEl.className = `quality-indicator quality-${tag.quality}`;
                }
            }
        };

        update();
        window.simulator.subscribe(path, update);
    });
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTagBindings);
} else {
    initTagBindings();
}
