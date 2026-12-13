// Build with -ldflags="-H windowsgui" so the wrapper itself has no console.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"syscall"
)

const createNoWindow = 0x08000000

func main() {
	if len(os.Args) < 2 {
		os.Exit(2)
	}
	cmd := exec.Command(os.Args[1], os.Args[2:]...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: createNoWindow}
	if err := cmd.Start(); err != nil {
		launchFailure(err)
		os.Exit(127)
	}
	if err := cmd.Wait(); err != nil {
		if status, ok := err.(*exec.ExitError); ok {
			os.Exit(status.ExitCode())
		}
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

// Only a failed Start proves the shell can't write its own exit record.
// Detached jobs discard stderr, so publish the diagnostic before the exit.
func launchFailure(err error) {
	message := fmt.Sprintf("windowless: %v\n", err)
	fmt.Fprint(os.Stderr, message)
	log, exit := os.Getenv("CLUTCH_JOB_LOG"), os.Getenv("CLUTCH_JOB_EXIT")
	if log == "" || exit == "" {
		return
	}
	writeNew(log, message)
	writeNew(exit, "127\n")
}

func writeNew(path, text string) {
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err == nil {
		defer f.Close()
		_, _ = f.WriteString(text)
	}
}
