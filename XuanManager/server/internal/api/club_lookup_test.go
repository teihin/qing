package api

import "testing"

func TestNormalizeClubIDsDropsPlaceholdersAndDuplicates(t *testing.T) {
	ids := normalizeClubIDs([]string{"535696", " 535696 ", "0", "", "479053"})
	if len(ids) != 2 || ids[0] != "535696" || ids[1] != "479053" {
		t.Fatalf("unexpected normalized club ids: %#v", ids)
	}
}
