import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  AppShell,
  Button,
  ButtonLink,
  EmptyState,
  ErrorState,
  Heading,
  IdentityCardFrame,
  Input,
  LoadingState,
  ResponsiveNav,
} from "./index";

describe("Button", () => {
  it("defaults to type=button so it never submits a form by accident", () => {
    render(<Button>Go</Button>);
    expect(screen.getByRole("button", { name: "Go" })).toHaveAttribute("type", "button");
  });

  it("fires onClick and does not when disabled", async () => {
    const onClick = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<Button onClick={onClick}>Go</Button>);
    await user.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
    rerender(
      <Button onClick={onClick} disabled>
        Go
      </Button>,
    );
    await user.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("ButtonLink renders a real link", () => {
    render(<ButtonLink href="#journey">See</ButtonLink>);
    expect(screen.getByRole("link", { name: "See" })).toHaveAttribute("href", "#journey");
  });
});

describe("Heading", () => {
  it("keeps semantic level independent of visual size", () => {
    render(
      <Heading as="h3" size="display">
        Title
      </Heading>,
    );
    expect(screen.getByRole("heading", { level: 3, name: "Title" })).toBeInTheDocument();
  });
});

describe("Input", () => {
  it("associates label, hint and error with the field", () => {
    render(<Input label="Handle" hint="Pick one." error="Too short." />);
    const field = screen.getByLabelText("Handle");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Pick one. Too short.");
  });

  it("is not marked invalid without an error", () => {
    render(<Input label="Name" />);
    expect(screen.getByLabelText("Name")).not.toHaveAttribute("aria-invalid");
  });
});

describe("states", () => {
  it("LoadingState is a polite status", () => {
    render(<LoadingState />);
    expect(screen.getByRole("status")).toHaveTextContent("Gathering the mist");
  });

  it("ErrorState is an alert and renders its recovery action", () => {
    render(<ErrorState title="Broken" action={<Button>Retry</Button>} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Broken");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("EmptyState shows title and description and no invented content", () => {
    render(<EmptyState title="Nothing yet" description="Come back later." />);
    expect(screen.getByRole("heading", { name: "Nothing yet" })).toBeInTheDocument();
    expect(screen.getByText("Come back later.")).toBeInTheDocument();
  });
});

describe("state heading levels", () => {
  it("default to h2 and follow headingLevel so they fit the page outline", () => {
    render(
      <>
        <EmptyState title="Default" />
        <EmptyState headingLevel="h3" title="Nested empty" />
        <ErrorState headingLevel="h3" title="Nested error" />
        <LoadingState headingLevel="h4" title="Nested loading" />
      </>,
    );
    expect(screen.getByRole("heading", { name: "Default", level: 2 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Nested empty", level: 3 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Nested error", level: 3 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Nested loading", level: 4 })).toBeInTheDocument();
  });
});

describe("IdentityCardFrame", () => {
  it("exposes an accessible name and renders only what it is given", () => {
    render(
      <IdentityCardFrame label="Test card">
        <p>Slot content</p>
      </IdentityCardFrame>,
    );
    const card = screen.getByRole("article", { name: "Test card" });
    expect(card).toHaveTextContent("Slot content");
  });

  it("hides decorative artwork from assistive tech", () => {
    render(
      <IdentityCardFrame label="Art card" artwork={<span>art</span>}>
        <p>x</p>
      </IdentityCardFrame>,
    );
    expect(screen.queryByText("art")).toBeInTheDocument();
    expect(screen.getByText("art").closest("[aria-hidden='true']")).not.toBeNull();
  });
});

describe("ResponsiveNav", () => {
  const items = [
    { href: "#home", label: "Home" },
    { href: "#about", label: "About" },
  ];

  it("marks the current page", () => {
    render(<ResponsiveNav label="Primary" items={items} currentPath="#about" />);
    const current = screen
      .getAllByRole("link", { name: "About", hidden: true })
      .filter((link) => link.getAttribute("aria-current") === "page");
    expect(current.length).toBeGreaterThan(0);
  });

  it("toggles the mobile menu, announces state and closes on Escape returning focus", async () => {
    const user = userEvent.setup();
    render(<ResponsiveNav label="Primary" items={items} />);
    const toggle = screen.getByRole("button", { name: "Menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");

    await user.click(toggle);
    expect(screen.getByRole("button", { name: "Close" })).toHaveAttribute("aria-expanded", "true");

    await user.keyboard("{Escape}");
    const closed = screen.getByRole("button", { name: "Menu" });
    expect(closed).toHaveAttribute("aria-expanded", "false");
    expect(closed).toHaveFocus();
  });

  it("closes the menu after choosing a link", async () => {
    const user = userEvent.setup();
    render(<ResponsiveNav label="Primary" items={items} />);
    await user.click(screen.getByRole("button", { name: "Menu" }));
    const mobileLink = screen.getAllByRole("link", { name: "About" }).at(-1)!;
    await user.click(mobileLink);
    expect(screen.getByRole("button", { name: "Menu" })).toHaveAttribute("aria-expanded", "false");
  });
});

describe("AppShell", () => {
  it("provides skip link, banner, main and footer landmarks", () => {
    render(
      <AppShell brand={<span>Brand</span>} nav={<nav aria-label="Primary" />} footer={<p>Foot</p>}>
        <p>Body</p>
      </AppShell>,
    );
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main");
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("Body");
    expect(screen.getByRole("contentinfo")).toHaveTextContent("Foot");
  });
});
