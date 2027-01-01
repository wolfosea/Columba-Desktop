// SPDX-License-Identifier: 0BSD

//go:build !windows && !(linux && cgo && !gtk3 && !android && !server && !purego)

package main

import "github.com/wailsapp/wails/v3/pkg/application"

func paintTitleBars([]application.Window, titleColours) {}
