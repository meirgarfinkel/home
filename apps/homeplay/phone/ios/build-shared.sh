#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# The shared Kotlin code as HomePlayShared.framework, for an iPhone (arm64) or, with "simulator", for the simulator
# on an Apple-silicon Mac. Gradle runs from the Android project, which includes the shared module.
set -euo pipefail
cd "$(dirname "$0")"
target=IosArm64; folder=iosArm64
if [[ "${1:-}" == simulator ]]; then target=IosSimulatorArm64; folder=iosSimulatorArm64; fi
(cd ../android && ./gradlew --no-daemon -q ":shared:linkReleaseFramework$target" \
  ":shared:assemble${target}MainResources" ":paper:assemble${target}MainResources")
rm -rf Frameworks && mkdir -p Frameworks/compose-resources
cp -R "../shared/build/bin/$folder/releaseFramework/HomePlayShared.framework" Frameworks/
# The pictures, icons and font the screens load, which the app carries in a folder of that name (Compose's resources)
for module in ../shared ../../../phone-shell/paper; do
  cp -R "$module/build/generated/compose/resourceGenerator/assembledResources/${folder}Main/composeResources/." \
    Frameworks/compose-resources/
done
echo "built Frameworks/HomePlayShared.framework ($folder)"
