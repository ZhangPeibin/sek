package retry

import (
	"fmt"
	"math/rand"
	"time"
)

func Do(fn func() error, retryable func(error) bool) error {
	var err error
	for attempt := 0; attempt < 3; attempt++ {
		if err = fn(); err == nil {
			return nil
		}
		if !retryable(err) {
			return err
		}
		delay := time.Duration(1<<attempt) * time.Second
		time.Sleep(delay + time.Duration(rand.Intn(100))*time.Millisecond)
	}
	return fmt.Errorf("retry budget exhausted: %w", err)
}
