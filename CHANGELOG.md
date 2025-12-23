# Changelog

All notable changes to Konomi Industrial Engine will be documented in this file.

## [Unreleased]

### Planned Features
- [ ] WebSocket real-time updates (currently simulated client-side)
- [ ] Backend API integration (currently using JS simulator)
- [ ] User authentication and role-based access
- [ ] Audit trail and electronic signatures
- [ ] Report generation (batch reports, alarm summaries)
- [ ] Mobile-responsive improvements
- [ ] Dark/light theme toggle
- [ ] Internationalization (i18n)

### Known Limitations
- All data is simulated client-side - no persistent storage
- Commands are simulated - no actual equipment control
- Historian data is generated on-the-fly
- No user authentication

---

## [0.1.0] - 2024-01-XX

### Added

#### Core Engine (Python Backend)
- **Tags Module (β)**: 3D TagDB with hierarchical organization
  - Multiple providers: SIM, OPC-UA, MQTT, Modbus, Calc
  - Tag caching with deadband filtering
  - Subscriber notifications

- **Equipment Module (δ)**: S88-compliant equipment model
  - Full PackML state machine implementation
  - Equipment hierarchy: Enterprise → Site → Area → Unit → EM → CM
  - Command handling with interlocks

- **Recipe Module (ε)**: S88 batch control
  - Recipe hierarchy: General → Site → Master → Control
  - Procedure/Operation/Phase structure
  - Standard phase library (Fill, Heat, Cool, Mix, etc.)

- **Alarm Module (ζ)**: ISA-18.2 alarm management
  - Full alarm lifecycle (NORMAL → UNACK → ACK → RTN)
  - Priority levels 1-4
  - Rationalization tools

- **Historian Module (η)**: Timeseries storage
  - Swinging Door compression
  - Retention policies with rollup

- **HMI Module (γ)**: ISA-101 compliant views
  - View levels L1-L5
  - Faceplate components
  - ISA-101 color system

- **Communication Module (θ)**: Industrial protocols
  - OPC-UA server skeleton
  - MQTT bridge skeleton
  - Internal pub/sub system

- **API Module**: REST and WebSocket endpoints
  - Full CRUD for tags, equipment, recipes, alarms
  - WebSocket subscriptions

#### GitHub Pages HMI
- **Landing Page** (`index.html`): Navigation hub with standards badges
- **Plant Overview** (`pages/overview.html`): L1 enterprise view with KPIs
- **Area View** (`pages/area.html`): L2 process area with equipment graphics
- **Unit Faceplate** (`pages/faceplate.html`): L3 full control interface
- **Alarms** (`pages/alarms.html`): Active alarms with ISA-18.2 states
- **Trends** (`pages/trends.html`): Historical data visualization
- **Batch Control** (`pages/batch.html`): S88 batch monitoring
- **Documentation** (`pages/docs.html`): Getting started guide

#### Assets
- **ISA-101 CSS** (`assets/css/isa101.css`): Complete style system
  - Gray backgrounds, meaningful colors
  - Equipment state colors
  - Alarm priority colors
  - Responsive layouts

- **Simulator** (`assets/js/simulator.js`): Client-side data simulation
  - Tag value simulation (sine, ramp, random)
  - PackML state machine
  - Alarm detection and lifecycle
  - Historical data generation

---

## Roadmap

### v0.2.0 - Backend Integration
- [ ] Connect HMI to actual Python backend
- [ ] Implement WebSocket real-time updates
- [ ] Add persistent tag configuration

### v0.3.0 - Authentication & Audit
- [ ] User login/logout
- [ ] Role-based access control
- [ ] Audit trail for commands

### v0.4.0 - Advanced Features
- [ ] Batch report generation
- [ ] Alarm suppression by design
- [ ] Equipment procedures

### v1.0.0 - Production Ready
- [ ] Full test coverage
- [ ] Performance optimization
- [ ] Deployment documentation

---

## How to Update Pages

### Adding a New Screen
1. Create `pages/your-screen.html`
2. Copy header/footer structure from existing page
3. Include `../assets/css/isa101.css` and `../assets/js/simulator.js`
4. Add navigation link in `index.html` and page headers

### Modifying Styles
1. Edit `assets/css/isa101.css`
2. Follow ISA-101 color conventions
3. Test on multiple screen sizes

### Adding Simulated Tags
1. Edit `assets/js/simulator.js`
2. Add tag in `init()` method using `createTag()`
3. Optionally add alarm with `createAlarm()`

### Example: Add New Tag
```javascript
// In simulator.js init()
this.createTag('Plant1/Area2/Tank2/Level/PV', {
    value: 50, min: 0, max: 100, unit: '%', mode: 'sine'
});
```

### Example: Add Equipment
```javascript
// In simulator.js init()
this.createEquipment('Plant1/Area2/Tank2', {
    name: 'Storage Tank 2',
    type: 'tank',
    state: 'idle',
    mode: 'auto'
});
```

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Follow existing code patterns
4. Test on GitHub Pages locally
5. Submit pull request

## License

MIT License - See LICENSE file
