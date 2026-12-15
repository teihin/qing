package api

import "testing"

func BenchmarkRenderCaptchaImage(b *testing.B) {
	for i := 0; i < b.N; i++ {
		if _, _, err := renderCaptchaImage(100, 50); err != nil {
			b.Fatal(err)
		}
	}
}
