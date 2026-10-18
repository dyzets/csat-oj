#!/bin/sh
cd "$(dirname "$0")" || exit
exec node scripts/build-styles.mjs
