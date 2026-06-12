import "@testing-library/jest-dom";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ActionBar from "@/components/ActionBar";

describe("ActionBar", () => {
  const defaultProps = {
    selectedCount: 3,
    totalCount: 10,
    targetCompany: "",
    targetRole: "",
    jd: "",
    onTargetCompanyChange: jest.fn(),
    onTargetRoleChange: jest.fn(),
    onJdChange: jest.fn(),
    onClearSelection: jest.fn(),
    onGenerate: jest.fn(),
    onSend: jest.fn(),
    generating: false,
    sending: false,
  };

  it("renders selection count", () => {
    render(<ActionBar {...defaultProps} />);
    expect(screen.getByText(/已选 3 \/ 10/)).toBeInTheDocument();
  });

  it("renders generate and send buttons", () => {
    render(<ActionBar {...defaultProps} />);
    expect(screen.getByText("全部生成 (3)")).toBeInTheDocument();
    expect(screen.getByText("全部发送 (3)")).toBeInTheDocument();
  });

  it("calls onGenerate with company and role", async () => {
    const user = userEvent.setup();
    const onGenerate = jest.fn();
    render(<ActionBar {...defaultProps} onGenerate={onGenerate} />);
    await user.type(screen.getByPlaceholderText(/目标公司/), "ByteDance");
    await user.type(screen.getByPlaceholderText(/目标岗位/), "Researcher");
    await user.click(screen.getByText("全部生成 (3)"));
    expect(onGenerate).toHaveBeenCalledWith("ByteDance", "Researcher");
  });
});
