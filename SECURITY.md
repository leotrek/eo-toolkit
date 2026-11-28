# Security policy

The initial 0.1.x development line receives security fixes as maintainer capacity
permits; no service-level commitment is offered. Use the latest available patch.

Do not disclose exploitable details, secrets or personal data in public issues.
Use GitHub private vulnerability reporting if enabled. Otherwise request a private
security contact from LeoTrek AI GmbH without including exploit details. A dedicated
security contact and private reporting setup must be confirmed before public release.
Include affected versions, platform, reproduction steps and likely impact privately.
Maintainers will assess the report, coordinate remediation and agree disclosure timing.

Raster processing depends on native GDAL/Rasterio libraries. Keep dependencies
updated and process untrusted inputs with suitable operating-system isolation.
