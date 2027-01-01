// SPDX-License-Identifier: 0BSD

//go:build windows

package main

import (
	"strconv"
	"syscall"
	"unsafe"

	"github.com/wailsapp/wails/v3/pkg/application"
)

var dwmSetWindowAttribute = syscall.NewLazyDLL("dwmapi.dll").NewProc("DwmSetWindowAttribute")

// DWM attribute numbers. The colours need Windows 11; Windows 10 only takes
// the dark title bar.
const (
	dwmDarkMode      = 20
	dwmBorderColour  = 34
	dwmCaptionColour = 35
	dwmTextColour    = 36
)

// colorRef turns #rrggbb into the 0x00bbggrr Windows expects.
func colorRef(hex string) uint32 {
	v, _ := strconv.ParseUint(hex[1:], 16, 32)
	return uint32(v>>16&0xff) | uint32(v&0xff00) | uint32(v&0xff)<<16
}

func paintTitleBars(windows []application.Window, c titleColours) {
	dark := uint32(0)
	if c.dark() {
		dark = 1
	}
	for _, w := range windows {
		native, ok := w.(*application.WebviewWindow)
		if !ok {
			continue
		}
		hwnd := uintptr(native.NativeWindow())
		if hwnd == 0 {
			continue
		}
		for _, a := range []struct {
			id    uintptr
			value uint32
		}{
			{dwmDarkMode, dark},
			{dwmBorderColour, colorRef(c.Background)},
			{dwmCaptionColour, colorRef(c.Background)},
			{dwmTextColour, colorRef(c.Text)},
		} {
			_, _, _ = dwmSetWindowAttribute.Call(hwnd, a.id, uintptr(unsafe.Pointer(&a.value)), unsafe.Sizeof(a.value))
		}
	}
}
