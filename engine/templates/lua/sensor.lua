return require("nxguard.handlers.ipxa_sensor").run({
    id = "{{render_name}}",
    ipxa_url = "{{ipxa_url}}",
    ipxa_key = "{{ipxa_key}}",
    blq_geo = "{{blq_geo}}",
    blq_rbl = "{{blq_rbl}}",
    trusted = "{{trusted}}",
})
