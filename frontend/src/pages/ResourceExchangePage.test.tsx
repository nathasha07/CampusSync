import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import * as resourceService from "../services/resourceService";
import type { ResourceRequest } from "../types/resource";
import { ResourceExchangePage } from "./ResourceExchangePage";

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter>
            <ResourceExchangePage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

function makeRequest(overrides: Partial<ResourceRequest>): ResourceRequest {
  return {
    id: 1,
    listing_id: 10,
    listing_title: "Sample Item",
    listing_status: "UNAVAILABLE",
    listing_preference: "LEND",
    requester_id: 2,
    requester_name: "Arjun",
    message: "Please share",
    proposed_return_date: null,
    status: "APPROVED",
    owner_response_note: null,
    decided_at: "2026-12-22T10:00:00",
    owner_confirmed_at: null,
    requester_confirmed_at: null,
    returned_at: null,
    completed_at: null,
    created_at: "2026-12-22T09:00:00",
    ...overrides,
  };
}

describe("ResourceExchangePage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders campus resource listings and search controls", async () => {
    vi.spyOn(resourceService, "listResources").mockResolvedValueOnce([
      {
        id: 1,
        owner_id: 99,
        owner_name: "Priya",
        owner_department: "CSE",
        title: "Engineering Mathematics Textbook",
        description: "Clean condition, semester 3",
        category: "BOOKS",
        condition: "GOOD",
        preference: "LEND",
        status: "AVAILABLE",
        pickup_location: "Main Library",
        image_url: null,
        moderation_note: null,
        created_at: null,
        updated_at: null,
      },
    ]);

    renderPage();

    await waitFor(() => {
      expect(screen.getByText(/Engineering Mathematics Textbook/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Request Item/i })).toBeInTheDocument();
    });
  });

  it("shows preference-specific actions on Incoming Requests and handles removed/null listings", async () => {
    vi.spyOn(resourceService, "listResources").mockResolvedValue([]);
    const returnSpy = vi
      .spyOn(resourceService, "markResourceReturned")
      .mockResolvedValue(
        makeRequest({ id: 101, listing_preference: "LEND", listing_status: "AVAILABLE", status: "RETURNED" })
      );
    const completeSpy = vi
      .spyOn(resourceService, "completeResourceRequest")
      .mockResolvedValue({
        request: makeRequest({
          id: 102,
          listing_preference: "EXCHANGE",
          owner_confirmed_at: "2026-12-22T12:00:00",
        }),
        completed: false,
      });

    vi.spyOn(resourceService, "listIncomingResourceRequests").mockResolvedValue([
      makeRequest({
        id: 101,
        listing_title: "Lend Oscilloscope",
        listing_status: "LENT_OUT",
        listing_preference: "LEND",
      }),
      makeRequest({
        id: 102,
        listing_title: "Exchange DBMS Book",
        listing_preference: "EXCHANGE",
        owner_confirmed_at: null,
      }),
      makeRequest({
        id: 103,
        listing_title: "Exchange CN Book",
        listing_preference: "EXCHANGE",
        owner_confirmed_at: "2026-12-22T11:00:00",
      }),
      makeRequest({
        id: 104,
        listing_title: "Free Notebook",
        listing_preference: "GIVE_AWAY",
      }),
      makeRequest({
        id: 105,
        listing_title: "Removed Legacy Item",
        listing_status: "REMOVED",
        listing_preference: null,
      }),
      makeRequest({
        id: 106,
        listing_title: "Removed Pending Item",
        listing_status: "REMOVED",
        listing_preference: "LEND",
        status: "PENDING",
      }),
    ]);

    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "Incoming Requests" }));

    await waitFor(() => {
      expect(screen.getByText("Lend Oscilloscope")).toBeInTheDocument();
    });

    const lendCard = screen.getByText("Lend Oscilloscope").closest("div.rounded-xl") as HTMLElement;
    const lendBtn = within(lendCard).getByRole("button", { name: "Mark Returned" });
    fireEvent.click(lendBtn);
    await waitFor(() => expect(returnSpy).toHaveBeenCalledWith(101));

    const exCard = screen.getByText("Exchange DBMS Book").closest("div.rounded-xl") as HTMLElement;
    const exBtn = within(exCard).getByRole("button", { name: "Confirm Exchange" });
    fireEvent.click(exBtn);
    await waitFor(() => expect(completeSpy).toHaveBeenCalledWith(102));

    const exWaitingCard = screen.getByText("Exchange CN Book").closest("div.rounded-xl") as HTMLElement;
    expect(within(exWaitingCard).queryByRole("button", { name: "Confirm Exchange" })).not.toBeInTheDocument();
    expect(within(exWaitingCard).getByText(/Waiting for requester/i)).toBeInTheDocument();

    const gaCard = screen.getByText("Free Notebook").closest("div.rounded-xl") as HTMLElement;
    expect(within(gaCard).queryByRole("button")).not.toBeInTheDocument();
    expect(within(gaCard).getByText(/Awaiting recipient confirmation/i)).toBeInTheDocument();

    const removedCard = screen.getByText("Removed Legacy Item").closest("div.rounded-xl") as HTMLElement;
    expect(within(removedCard).getByText("Listing removed")).toBeInTheDocument();
    expect(within(removedCard).getByText("Preference unavailable")).toBeInTheDocument();
    expect(within(removedCard).queryByRole("button", { name: "Mark Returned" })).not.toBeInTheDocument();

    const removedPendingCard = screen.getByText("Removed Pending Item").closest("div.rounded-xl") as HTMLElement;
    expect(within(removedPendingCard).queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(within(removedPendingCard).getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });

  it("shows preference-specific actions on My Requests for LEND, EXCHANGE, and GIVE_AWAY", async () => {
    vi.spyOn(resourceService, "listResources").mockResolvedValue([]);
    const completeSpy = vi
      .spyOn(resourceService, "completeResourceRequest")
      .mockResolvedValue({
        request: makeRequest({
          id: 204,
          listing_preference: "GIVE_AWAY",
          status: "COMPLETED",
        }),
        completed: true,
      });

    vi.spyOn(resourceService, "listMyResourceRequests").mockResolvedValue([
      makeRequest({
        id: 201,
        listing_title: "Borrowed Kit",
        listing_status: "LENT_OUT",
        listing_preference: "LEND",
      }),
      makeRequest({
        id: 202,
        listing_title: "Swap Algorithm Book",
        listing_preference: "EXCHANGE",
        requester_confirmed_at: null,
      }),
      makeRequest({
        id: 203,
        listing_title: "Swap Compiler Book",
        listing_preference: "EXCHANGE",
        requester_confirmed_at: "2026-12-22T11:00:00",
      }),
      makeRequest({
        id: 204,
        listing_title: "Giveaway Calculator",
        listing_preference: "GIVE_AWAY",
        listing_status: "REMOVED",
      }),
    ]);

    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "My Requests" }));

    await waitFor(() => {
      expect(screen.getByText("Borrowed Kit")).toBeInTheDocument();
    });

    const lendCard = screen.getByText("Borrowed Kit").closest("div.rounded-xl") as HTMLElement;
    expect(within(lendCard).queryByRole("button")).not.toBeInTheDocument();
    expect(within(lendCard).getByText(/Awaiting owner return confirmation/i)).toBeInTheDocument();

    const exCard = screen.getByText("Swap Algorithm Book").closest("div.rounded-xl") as HTMLElement;
    fireEvent.click(within(exCard).getByRole("button", { name: "Confirm Exchange" }));
    await waitFor(() => expect(completeSpy).toHaveBeenCalledWith(202));

    const exWaitingCard = screen.getByText("Swap Compiler Book").closest("div.rounded-xl") as HTMLElement;
    expect(within(exWaitingCard).queryByRole("button", { name: "Confirm Exchange" })).not.toBeInTheDocument();
    expect(within(exWaitingCard).getByText(/Waiting for owner/i)).toBeInTheDocument();

    const gaCard = screen.getByText("Giveaway Calculator").closest("div.rounded-xl") as HTMLElement;
    expect(within(gaCard).getByText("Listing removed")).toBeInTheDocument();
    fireEvent.click(within(gaCard).getByRole("button", { name: "Confirm Receipt" }));
    await waitFor(() => expect(completeSpy).toHaveBeenCalledWith(204));
  });

  it("hides the owner availability toggle for LENT_OUT and REMOVED listings", async () => {
    vi.spyOn(resourceService, "listResources").mockImplementation(async (params) => {
      if (params?.owner_id === "me") {
        return [
          {
            id: 301,
            owner_id: 1,
            owner_name: "Owner",
            owner_department: "CSE",
            title: "Available Book",
            description: "Ready",
            category: "BOOKS",
            condition: "GOOD",
            preference: "LEND",
            status: "AVAILABLE",
            pickup_location: null,
            image_url: null,
            moderation_note: null,
            created_at: null,
            updated_at: null,
          },
          {
            id: 302,
            owner_id: 1,
            owner_name: "Owner",
            owner_department: "CSE",
            title: "Unavailable Book",
            description: "Paused",
            category: "BOOKS",
            condition: "GOOD",
            preference: "LEND",
            status: "UNAVAILABLE",
            pickup_location: null,
            image_url: null,
            moderation_note: null,
            created_at: null,
            updated_at: null,
          },
          {
            id: 303,
            owner_id: 1,
            owner_name: "Owner",
            owner_department: "CSE",
            title: "Lent Out Kit",
            description: "Borrowed",
            category: "ELECTRONICS",
            condition: "GOOD",
            preference: "LEND",
            status: "LENT_OUT",
            pickup_location: null,
            image_url: null,
            moderation_note: null,
            created_at: null,
            updated_at: null,
          },
          {
            id: 304,
            owner_id: 1,
            owner_name: "Owner",
            owner_department: "CSE",
            title: "Removed Item",
            description: "Moderated",
            category: "OTHER",
            condition: "FAIR",
            preference: "GIVE_AWAY",
            status: "REMOVED",
            pickup_location: null,
            image_url: null,
            moderation_note: null,
            created_at: null,
            updated_at: null,
          },
        ];
      }
      return [];
    });

    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "My Listings" }));

    await waitFor(() => {
      expect(screen.getByText("Available Book")).toBeInTheDocument();
    });

    const availCard = screen.getByText("Available Book").closest("div.rounded-xl") as HTMLElement;
    expect(within(availCard).getByRole("button", { name: "Mark Unavailable" })).toBeInTheDocument();

    const unavailCard = screen.getByText("Unavailable Book").closest("div.rounded-xl") as HTMLElement;
    expect(within(unavailCard).getByRole("button", { name: "Mark Available" })).toBeInTheDocument();

    const lentCard = screen.getByText("Lent Out Kit").closest("div.rounded-xl") as HTMLElement;
    expect(within(lentCard).queryByRole("button", { name: /Mark (Available|Unavailable)/i })).not.toBeInTheDocument();

    const remCard = screen.getByText("Removed Item").closest("div.rounded-xl") as HTMLElement;
    expect(within(remCard).queryByRole("button", { name: /Mark (Available|Unavailable)/i })).not.toBeInTheDocument();
  });
});
