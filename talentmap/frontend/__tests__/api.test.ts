import { searchCandidates, sendOutreach, generateDrafts, updateDraft, getOutreachRecords } from "@/lib/api";

const mockFetch = jest.fn();
global.fetch = mockFetch;

describe("api", () => {
  beforeEach(() => {
    mockFetch.mockReset();
  });

  describe("searchCandidates", () => {
    it("sends POST request with correct payload", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ total: 1, results: [], search_mode: "fulltext" }),
      });

      const result = await searchCandidates("RLHF", 1);
      expect(result).toEqual({ total: 1, results: [], search_mode: "fulltext" });
      expect(mockFetch).toHaveBeenCalledWith(
        "http://localhost:8000/api/search",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ query: "RLHF", page: 1, page_size: 20, min_papers: 1, sort_by: "relevance", email_only: true }),
        })
      );
    });
  });

  describe("generateDrafts", () => {
    it("sends POST with candidate IDs and params", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ batch_id: "b1", drafts: [] }),
      });
      const result = await generateDrafts(["1", "2"], "ByteDance", "Researcher", "JD text", "req text");
      expect(result.batch_id).toBe("b1");
      expect(mockFetch).toHaveBeenCalledWith(
        "http://localhost:8000/api/outreach/generate",
        expect.objectContaining({
          method: "POST",
          body: expect.stringContaining("ByteDance"),
        })
      );
    });
  });

  describe("updateDraft", () => {
    it("sends PUT with subject and body", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ record_id: "r1", status: "draft" }),
      });
      const result = await updateDraft("r1", "Subject", "Body");
      expect(result.status).toBe("draft");
      expect(mockFetch).toHaveBeenCalledWith(
        "http://localhost:8000/api/outreach/drafts/r1",
        expect.objectContaining({ method: "PUT", body: expect.stringContaining("Subject") })
      );
    });
  });

  describe("sendOutreach", () => {
    it("sends POST with candidate IDs and jd/requirements", async () => {
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ task_id: "task-1", status: "processing", total: 2, sent: 0, failed: 0, results: [] }),
      });
      const result = await sendOutreach(["1", "2"], "ByteDance", "Researcher", "JD", "Req");
      expect(result.task_id).toBe("task-1");
      expect(mockFetch).toHaveBeenCalledWith(
        "http://localhost:8000/api/outreach/send",
        expect.objectContaining({ method: "POST", body: expect.stringContaining("JD") })
      );
    });
  });

  describe("getOutreachRecords", () => {
    it("returns records on success", async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, json: async () => [{ id: "1", status: "sent" }] });
      const records = await getOutreachRecords(1);
      expect(records).toHaveLength(1);
    });
    it("returns empty on failure", async () => {
      mockFetch.mockResolvedValueOnce({ ok: false });
      const records = await getOutreachRecords(1);
      expect(records).toEqual([]);
    });
  });
});
