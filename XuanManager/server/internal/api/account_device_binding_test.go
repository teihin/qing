package api

import (
	"bytes"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestAccountBindingDecision(t *testing.T) {
	bound := accountDeviceBinding{Account: "a000001", DevicePubHash: "hash-a", DevicePub: "pub-a", Platform: "ios"}
	cases := []struct {
		name  string
		bound accountDeviceBinding
		found bool
		hash  string
		pub   string
		want  string
	}{
		{"first bind allowed", accountDeviceBinding{}, false, "hash-a", "pub-a", accountBindingDecisionBind},
		{"same device matches", bound, true, "hash-a", "pub-a", accountBindingDecisionMatch},
		{"different device rejected", bound, true, "hash-b", "pub-b", accountBindingDecisionReject},
		{"android trying ios binding rejected", bound, true, "hash-android", "pub-android", accountBindingDecisionReject},
		{"same hash different pub rejected", bound, true, "hash-a", "pub-b", accountBindingDecisionReject},
		{"same pub different hash rejected", bound, true, "hash-b", "pub-a", accountBindingDecisionReject},
		{"empty hash rejected", bound, true, "", "pub-a", accountBindingDecisionReject},
		{"empty pub rejected", bound, true, "hash-a", "", accountBindingDecisionReject},
		{"unbound empty allowed to bind later", accountDeviceBinding{}, false, "", "", accountBindingDecisionBind},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := accountBindingDecision(tc.bound, tc.found, tc.hash, tc.pub); got != tc.want {
				t.Fatalf("decision = %q, want %q", got, tc.want)
			}
		})
	}
}

func TestNativeDeviceBindingPlatform(t *testing.T) {
	for _, p := range []string{"android", "ios", "iOS", "ANDROID", "web", "WEB"} {
		if !accountDeviceBindingPlatform(p) {
			t.Fatalf("platform %q should bind", p)
		}
	}
	for _, p := range []string{"worker", ""} {
		if accountDeviceBindingPlatform(p) {
			t.Fatalf("platform %q must not bind", p)
		}
	}
}

func TestDeviceBindingPlatformAllowed(t *testing.T) {
	cases := []struct {
		platform string
		trust    int
		want     bool
	}{
		{"ios", 0, true},
		{"web", 0, true},
		{"android", 2, true},
		{"android", 3, true},
		{"android", 0, false},
		{"android", 1, false},
		{"worker", 3, false},
		{"", 3, false},
	}
	for _, tc := range cases {
		if got := deviceBindingPlatformAllowed(tc.platform, tc.trust); got != tc.want {
			t.Fatalf("platform=%q trust=%d: got %v want %v", tc.platform, tc.trust, got, tc.want)
		}
	}
}

func TestServiceUnbindAccountDeviceBindingRequiresValidAccount(t *testing.T) {
	s := &Server{}
	request := httptest.NewRequest(http.MethodPost, "/api/service/account-device-binding/unbind", bytes.NewBufferString(`{}`))
	response := httptest.NewRecorder()
	s.handleServiceUnbindAccountDeviceBinding(response, request)
	if response.Code != http.StatusBadRequest || !strings.Contains(response.Body.String(), "INVALID_ACCOUNT") {
		t.Fatalf("unexpected response: %d %s", response.Code, response.Body.String())
	}
}
