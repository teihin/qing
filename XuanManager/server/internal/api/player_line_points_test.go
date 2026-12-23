package api

import "testing"

func i64(value int64) *int64 { return &value }

func TestSummarizeAgentLinePointsIncludesSelfAndAllDescendants(t *testing.T) {
	members := []clubMemberNode{
		{PlayerID: "owner", Role: "owner", ClubGold: i64(9000)},
		{PlayerID: "agent", Role: "agent", IsAgent: true, UpperID: "owner", ClubGold: i64(100)},
		{PlayerID: "child-agent", Role: "agent", IsAgent: true, UpperID: "agent", ClubGold: i64(50)},
		{PlayerID: "grandchild", Role: "member", UpperID: "child-agent", ClubGold: i64(-20)},
		{PlayerID: "child-no-record", Role: "member", UpperID: "agent", ClubGold: nil},
		{PlayerID: "other", Role: "member", UpperID: "owner", ClubGold: i64(999)},
	}
	total, ok := summarizeAgentLinePoints(members, "agent")
	if !ok {
		t.Fatal("expected active agent to be eligible")
	}
	if total.Self != 100 || total.Downline != 30 || total.Count != 3 {
		t.Fatalf("unexpected total: %+v, want self=100 downline=30 count=3", total)
	}
	if total.Self+total.Downline != 130 {
		t.Fatalf("totalPoints = %d, want 130 (self included)", total.Self+total.Downline)
	}
}

func TestSummarizeAgentLinePointsOnlySelfWithoutDownline(t *testing.T) {
	members := []clubMemberNode{
		{PlayerID: "owner", Role: "owner", ClubGold: i64(500)},
		{PlayerID: "agent", Role: "agent", IsAgent: true, UpperID: "owner", ClubGold: i64(-15)},
	}
	total, ok := summarizeAgentLinePoints(members, "agent")
	if !ok || total.Self != -15 || total.Downline != 0 || total.Count != 0 {
		t.Fatalf("unexpected total: %+v ok=%v", total, ok)
	}
}

func TestSummarizeAgentLinePointsRejectsNonAgent(t *testing.T) {
	members := []clubMemberNode{
		{PlayerID: "owner", Role: "owner", ClubGold: i64(500)},
		{PlayerID: "member", Role: "member", UpperID: "owner", ClubGold: i64(20)},
	}
	for _, id := range []string{"owner", "member", "missing", ""} {
		if _, ok := summarizeAgentLinePoints(members, id); ok {
			t.Fatalf("player %q must not be treated as an agent", id)
		}
	}
}

func TestSummarizeAgentLinePointsHandlesCycleAndSelfParent(t *testing.T) {
	members := []clubMemberNode{
		{PlayerID: "agent", Role: "agent", IsAgent: true, UpperID: "c", ClubGold: i64(10)},
		{PlayerID: "b", Role: "member", UpperID: "agent", ClubGold: i64(20)},
		{PlayerID: "c", Role: "member", UpperID: "b", ClubGold: i64(30)},
		{PlayerID: "self-parent", Role: "member", UpperID: "self-parent", ClubGold: i64(1000)},
	}
	total, ok := summarizeAgentLinePoints(members, "agent")
	if !ok || total.Self != 10 || total.Downline != 50 || total.Count != 2 {
		t.Fatalf("cycle must be counted once, got %+v ok=%v", total, ok)
	}
}
