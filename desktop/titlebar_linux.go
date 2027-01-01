// SPDX-License-Identifier: 0BSD

//go:build linux && cgo && !gtk3 && !android && !server && !purego

package main

/*
#cgo pkg-config: gtk4
#include <stdlib.h>
#include <gtk/gtk.h>

static GtkCssProvider *title_css = NULL;

static void warrigal_title_css(const char *css, int dark) {
	GdkDisplay *display = gdk_display_get_default();
	if (display == NULL) {
		return;
	}
	if (title_css == NULL) {
		title_css = gtk_css_provider_new();
		gtk_style_context_add_provider_for_display(display, GTK_STYLE_PROVIDER(title_css),
			GTK_STYLE_PROVIDER_PRIORITY_APPLICATION + 1);
	}
	gtk_css_provider_load_from_string(title_css, css);
	// Where the window manager draws the title bar, ask for its dark or light one.
	g_object_set(gtk_settings_get_default(), "gtk-application-prefer-dark-theme", dark, NULL);
}
*/
import "C"

import (
	"fmt"
	"unsafe"

	"github.com/wailsapp/wails/v3/pkg/application"
)

func paintTitleBars(_ []application.Window, c titleColours) {
	css := C.CString(fmt.Sprintf(`headerbar, headerbar:backdrop, .titlebar, .titlebar:backdrop {
	background: %[1]s; color: %[2]s; box-shadow: none; border-color: %[1]s; }
headerbar windowcontrols button, headerbar .title { color: %[2]s; }`, c.Background, c.Text))
	defer C.free(unsafe.Pointer(css))
	dark := C.int(0)
	if c.dark() {
		dark = 1
	}
	C.warrigal_title_css(css, dark)
}
