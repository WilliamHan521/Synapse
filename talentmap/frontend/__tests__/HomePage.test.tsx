/**
 * @jest-environment jsdom
 */
import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Home from "@/app/page";

jest.mock("@/lib/api", () => ({
  searchCandidates: jest.fn(),
  generateDrafts: jest.fn(),
  generateDraftsWithJob: jest.fn(),
  sendOutreach: jest.fn(),
  sendOutreachWithJob: jest.fn(),
  getOutreachTask: jest.fn(),
  updateDraft: jest.fn(),
  createJob: jest.fn(),
  listJobs: jest.fn().mockResolvedValue([]),
  fetchCategories: jest.fn().mockResolvedValue([]),
}));

const mockApi = jest.requireMock("@/lib/api");

const mockResults = [
  {
    id: "1",
    name: "Jane Smith",
    affiliation: "Stanford University",
    email: "jane@example.com",
    topics: ["RLHF"],
    paper_count: 28,
    citation_count: 3420,
    h_index: 22,
    has_email: true,
    email_status: "available" as const,
    email_verified: false,
    recent_papers: [{ title: "Constitutional AI", year: 2025, venue: "NeurIPS", url: "https://example.com/1" }],
  },
  {
    id: "2",
    name: "John Doe",
    affiliation: "MIT",
    email: "",
    topics: ["alignment"],
    paper_count: 15,
    citation_count: 1200,
    h_index: 10,
    has_email: false,
    email_status: "missing" as const,
    email_verified: false,
  },
];

describe("Home Page", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("renders title and subtitle", () => {
    render(<Home />);
    expect(screen.getByText("TalentMap")).toBeInTheDocument();
    expect(screen.getByText("AI 高端人才寻访工具")).toBeInTheDocument();
  });

  it("shows candidates after search", async () => {
    const user = userEvent.setup();
    mockApi.searchCandidates.mockResolvedValue({
      total: 2,
      results: mockResults,
      search_mode: "fulltext",
    });

    render(<Home />);
    await user.type(screen.getByPlaceholderText(/输入研究方向/), "RLHF");
    await user.click(screen.getByRole("button", { name: "搜索" }));

    expect(await screen.findByText("Jane Smith")).toBeInTheDocument();
    expect(await screen.findByText("John Doe")).toBeInTheDocument();
  });

  it("shows ActionBar with split buttons after search", async () => {
    const user = userEvent.setup();
    mockApi.searchCandidates.mockResolvedValue({
      total: 2,
      results: mockResults,
      search_mode: "fulltext",
    });

    render(<Home />);
    await user.type(screen.getByPlaceholderText(/输入研究方向/), "RLHF");
    await user.click(screen.getByRole("button", { name: "搜索" }));

    expect(await screen.findByText("全部生成 (0)")).toBeInTheDocument();
    expect(await screen.findByText("全部发送 (0)")).toBeInTheDocument();
  });

  it("selects and deselects candidates", async () => {
    const user = userEvent.setup();
    mockApi.searchCandidates.mockResolvedValue({
      total: 2,
      results: mockResults,
      search_mode: "fulltext",
    });

    render(<Home />);
    await user.type(screen.getByPlaceholderText(/输入研究方向/), "RLHF");
    await user.click(screen.getByRole("button", { name: "搜索" }));

    const checkboxes = await screen.findAllByRole("checkbox");
    await user.click(checkboxes[0]);
    expect(screen.getByText(/已选 1 \/ 2/)).toBeInTheDocument();

    await user.click(screen.getByText("全选"));
    expect(screen.getByText(/已选 2 \/ 2/)).toBeInTheDocument();

    await user.click(screen.getByText("清除"));
    expect(screen.getByText(/已选 0 \/ 2/)).toBeInTheDocument();
  });
});
