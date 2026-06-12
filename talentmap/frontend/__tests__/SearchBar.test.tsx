import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import SearchBar from "@/components/SearchBar";

describe("SearchBar", () => {
  it("renders search input and button", () => {
    render(<SearchBar onSearch={() => {}} loading={false} />);
    expect(screen.getByPlaceholderText(/输入研究方向/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "搜索" })).toBeInTheDocument();
  });

  it("disables button when input is empty", () => {
    render(<SearchBar onSearch={() => {}} loading={false} />);
    expect(screen.getByRole("button", { name: "搜索" })).toBeDisabled();
  });

  it("enables button when input has text", async () => {
    const user = userEvent.setup();
    render(<SearchBar onSearch={() => {}} loading={false} />);
    const input = screen.getByPlaceholderText(/输入研究方向/);
    await user.type(input, "RLHF");
    expect(screen.getByRole("button", { name: "搜索" })).toBeEnabled();
  });

  it("shows loading text when loading is true", () => {
    render(<SearchBar onSearch={() => {}} loading={true} />);
    expect(screen.getByRole("button", { name: "搜索中..." })).toBeDisabled();
  });

  it("calls onSearch on form submit", async () => {
    const user = userEvent.setup();
    const onSearch = jest.fn();
    render(<SearchBar onSearch={onSearch} loading={false} />);
    const input = screen.getByPlaceholderText(/输入研究方向/);
    await user.type(input, "RLHF");
    await user.click(screen.getByRole("button", { name: "搜索" }));
    expect(onSearch).toHaveBeenCalledWith("RLHF");
  });

  it("does not call onSearch with empty/whitespace query", async () => {
    const user = userEvent.setup();
    const onSearch = jest.fn();
    render(<SearchBar onSearch={onSearch} loading={false} />);
    const input = screen.getByPlaceholderText(/输入研究方向/);
    await user.type(input, "   ");
    const btn = screen.getByRole("button", { name: "搜索" });
    expect(btn).toBeDisabled();
    await user.click(btn);
    expect(onSearch).not.toHaveBeenCalled();
  });
});
