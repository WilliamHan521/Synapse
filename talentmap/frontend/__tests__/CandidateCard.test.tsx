import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CandidateCard from "@/components/CandidateCard";
import type { Candidate } from "@/lib/types";

const mockCandidate: Candidate = {
  id: "1",
  name: "Jane Smith",
  affiliation: "Stanford University",
  email: "jane@example.com",
  topics: ["RLHF", "alignment", "constitutional AI"],
  paper_count: 28,
  citation_count: 3420,
  h_index: 22,
  has_email: true,
  email_status: "available",
  email_verified: false,
  inferred_company: "Stanford University",
  recent_papers: [
    { title: "Constitutional AI", year: 2025, venue: "NeurIPS", url: "https://example.com/1" },
    { title: "RLHF Advances", year: 2024, venue: "ICML", url: "https://example.com/2" },
  ],
};

const cardProps = {
  candidate: mockCandidate,
  selected: false,
  onToggle: jest.fn(),
  hasDraft: false,
  onGenerate: jest.fn(),
  onSend: jest.fn(),
  generating: false,
  sending: false,
};

describe("CandidateCard", () => {
  it("renders candidate name and affiliation", () => {
    render(<CandidateCard {...cardProps} />);
    expect(screen.getByText("Jane Smith")).toBeInTheDocument();
    expect(screen.getByText("Stanford University")).toBeInTheDocument();
  });

  it("renders generate and send buttons", () => {
    render(<CandidateCard {...cardProps} />);
    expect(screen.getByText("生成")).toBeInTheDocument();
    expect(screen.getByText("发送")).toBeInTheDocument();
  });

  it("shows draft badge when hasDraft", () => {
    render(<CandidateCard {...cardProps} hasDraft={true} />);
    expect(screen.getByText("更新")).toBeInTheDocument();
    expect(screen.getByText("草稿")).toBeInTheDocument();
  });

  it("calls onGenerate when clicking generate button", async () => {
    const user = userEvent.setup();
    const onGenerate = jest.fn();
    render(<CandidateCard {...cardProps} onGenerate={onGenerate} />);
    await user.click(screen.getByText("生成"));
    expect(onGenerate).toHaveBeenCalledWith("1");
  });

  it("calls onSend when clicking send button", async () => {
    const user = userEvent.setup();
    const onSend = jest.fn();
    render(<CandidateCard {...cardProps} onSend={onSend} />);
    await user.click(screen.getByText("发送"));
    expect(onSend).toHaveBeenCalledWith("1");
  });
});
