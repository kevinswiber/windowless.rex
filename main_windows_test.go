package main

import (
	"bytes"
	"crypto/sha256"
	"debug/pe"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"
)

func TestPluginRevision(t *testing.T) {
	source, err := os.ReadFile("main_windows.go")
	if err != nil {
		t.Fatal(err)
	}
	plugin, err := os.ReadFile("lua/windowless/init.lua")
	if err != nil {
		t.Fatal(err)
	}
	hash := sha256.Sum256(source)
	want := fmt.Sprintf("local revision = \"%x\"", hash[:8])
	if !bytes.Contains(plugin, []byte(want)) {
		t.Fatalf("update lua/windowless/init.lua to %s", want)
	}
}

func TestChild(t *testing.T) {
	if os.Getenv("WINDOWLESS_TEST") != "雪 & !" {
		return
	}
	cwd, _ := os.Getwd()
	input, _ := io.ReadAll(os.Stdin)
	json.NewEncoder(os.Stdout).Encode(append([]string{cwd, string(input)}, os.Args[3:]...))
	os.Stderr.WriteString("diagnostic")
	os.Exit(37)
}

func TestLauncher(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "雪 & (test) ! ^ %PATH%")
	if err := os.Mkdir(dir, 0700); err != nil {
		t.Fatal(err)
	}
	launcher := filepath.Join(dir, "windowless.exe")
	build := exec.Command("go", "build", "-ldflags=-H windowsgui", "-o", launcher, ".")
	if out, err := build.CombinedOutput(); err != nil {
		t.Fatalf("%v: %s", err, out)
	}
	image, err := pe.Open(launcher)
	if err != nil {
		t.Fatal(err)
	}
	image.Close()
	// Windows can keep an emulated x64 image mapped briefly after Wait.
	t.Cleanup(func() {
		for i := 0; i < 50; i++ {
			if os.Remove(launcher) == nil {
				return
			}
			time.Sleep(50 * time.Millisecond)
		}
	})
	if image.OptionalHeader.(*pe.OptionalHeader64).Subsystem != pe.IMAGE_SUBSYSTEM_WINDOWS_GUI {
		t.Fatal("expected GUI executable")
	}
	self, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	args := []string{"", "two words", "雪", "a\"b", "a b\\", "&|()%PATH%!^"}
	cmd := exec.Command(launcher, append([]string{self, "-test.run=^TestChild$", "--"}, args...)...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), "WINDOWLESS_TEST=雪 & !")
	cmd.Stdin = strings.NewReader("in\x00put")
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	out, err := cmd.Output()
	if err == nil || cmd.ProcessState.ExitCode() != 37 || stderr.String() != "diagnostic" {
		t.Fatalf("%v: %s %s", err, out, &stderr)
	}
	var got []string
	want := append([]string{dir, "in\x00put"}, args...)
	if json.Unmarshal(out, &got) != nil || !reflect.DeepEqual(got, want) {
		t.Fatalf("got %q, want %q", got, want)
	}

	log, exit := filepath.Join(dir, "output.log"), filepath.Join(dir, "exit")
	cmd = exec.Command(launcher, filepath.Join(dir, "missing.exe"))
	cmd.Env = append(os.Environ(), "CLUTCH_JOB_LOG="+log, "CLUTCH_JOB_EXIT="+exit)
	diagnostic, err := cmd.CombinedOutput()
	record, _ := os.ReadFile(exit)
	message, _ := os.ReadFile(log)
	if err == nil || cmd.ProcessState.ExitCode() != 127 || string(record) != "127\n" ||
		!bytes.Contains(message, []byte("missing.exe")) || !bytes.Equal(message, diagnostic) {
		t.Fatalf("failed start: %v %s %s %s", err, diagnostic, message, record)
	}
}
