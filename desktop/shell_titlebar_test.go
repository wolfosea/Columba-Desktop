// SPDX-License-Identifier: 0BSD

package main

import (
	"os"
	"testing"
)

func TestTitleColours(t *testing.T) {
	dir := t.TempDir()
	if got := loadTitleColours(dir); got != defaultTitleColours {
		t.Fatalf("missing file gave %+v", got)
	}
	bad := `{"background":"#000000;} * {color:red","text":"#ffffff"}`
	if err := os.WriteFile(titleColoursPath(dir), []byte(bad), 0o600); err != nil {
		t.Fatal(err)
	}
	if got := loadTitleColours(dir); got != defaultTitleColours {
		t.Fatalf("unsafe value was accepted: %+v", got)
	}
	if !defaultTitleColours.dark() || (titleColours{Background: "#f8efd8", Text: "#000000"}).dark() {
		t.Fatal("dark() is wrong")
	}
}
