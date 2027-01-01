// SPDX-License-Identifier: 0BSD

package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"strconv"

	"github.com/wailsapp/wails/v3/pkg/application"
)

// titleColours is what the window's title bar is painted with, so it follows
// the theme chosen in the app.
type titleColours struct {
	Background string `json:"background"`
	Text       string `json:"text"`
}

// Spinifex Gold, dark: used until the app has reported its own colours.
var defaultTitleColours = titleColours{Background: "#110e04", Text: "#f2e8dc"}

var hexColour = regexp.MustCompile(`^#[0-9a-fA-F]{6}$`)

// The values end up in a style sheet, so nothing but #rrggbb is accepted.
func (c titleColours) valid() bool {
	return hexColour.MatchString(c.Background) && hexColour.MatchString(c.Text)
}

// dark reports whether the background needs light window controls.
func (c titleColours) dark() bool {
	v, _ := strconv.ParseUint(c.Background[1:], 16, 32)
	r, g, b := float64(v>>16&0xff), float64(v>>8&0xff), float64(v&0xff)
	return 0.299*r+0.587*g+0.114*b < 128
}

func titleColoursPath(storageDir string) string {
	return filepath.Join(storageDir, "desktop-title-colours.json")
}

func loadTitleColours(storageDir string) titleColours {
	var c titleColours
	data, err := os.ReadFile(titleColoursPath(storageDir))
	if err != nil || json.Unmarshal(data, &c) != nil || !c.valid() {
		return defaultTitleColours
	}
	return c
}

func (s *shellState) applyTitleBar() {
	s.paintTitleBar(loadTitleColours(s.storageDir))
}

func (s *shellState) paintTitleBar(c titleColours) {
	windows := s.allWindows()
	application.InvokeAsync(func() { paintTitleBars(windows, c) })
}

func (s *shellState) setTitleColours(background, text string) {
	c := titleColours{Background: background, Text: text}
	if !c.valid() {
		return
	}
	if data, err := json.Marshal(c); err == nil {
		_ = os.WriteFile(titleColoursPath(s.storageDir), data, 0o600)
	}
	s.paintTitleBar(c)
}
