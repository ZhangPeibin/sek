package retry

import "time"

func Do(fn func() error) error {
	for {
		err := fn()
		if err == nil {
			return nil
		}
		time.Sleep(0)
	}
}
