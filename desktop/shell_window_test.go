package main

import (
	"os"
	"strings"
	"testing"

	"github.com/Quad4-Software/MeshChatX/desktop/internal/settings"
)

func TestSavedMainWindowSize(t *testing.T) {
	dir := t.TempDir()
	if w, h, m := savedMainWindowSize(dir, 1500, 800); w != 1500 || h != 800 || m {
		t.Fatalf("no saved state: got %d %d %v", w, h, m)
	}
	settings.SaveWindowState(dir, settings.WindowState{Width: 1100, Height: 700, X: 5, Y: 5, Maximized: true})
	if w, h, m := savedMainWindowSize(dir, 1500, 800); w != 1100 || h != 700 || !m {
		t.Fatalf("saved state: got %d %d %v", w, h, m)
	}
}

// The second start froze because the saved size was applied before app.Run:
// SetSize waits for a main loop that has not started.
func TestRestoreWindowStateDoesNotResizeBeforeRun(t *testing.T) {
	src, err := os.ReadFile("shell_window.go")
	if err != nil {
		t.Fatal(err)
	}
	body := string(src)
	body = body[strings.Index(body, "func (s *shellState) restoreWindowState("):]
	body = body[:strings.Index(body, "\n}\n")]
	hook := strings.Index(body, "WindowShow")
	apply := strings.Index(body, "applySavedMainWindowGeometry(")
	if hook < 0 || apply < hook {
		t.Fatal("saved geometry must only be applied from the WindowShow hook")
	}
}
