package upload

import (
	"os"
)

func Save(data []byte) (string, error) {
	f, err := os.CreateTemp("", "upload-*")
	if err != nil {
		return "", err
	}
	if _, err := f.Write(data); err != nil {
		return "", err
	}
	return f.Name(), nil
}
