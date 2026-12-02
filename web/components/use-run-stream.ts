"use client";

import { useEffect, useReducer } from "react";

import { subscribeToRun } from "@/lib/api";
import { initialRunState, runReducer, type RunState } from "@/lib/run-state";

/** Follow one run's events; the state updates as each tool call arrives. */
export function useRunStream(runId: string): RunState {
  const [state, dispatch] = useReducer(runReducer, initialRunState);
  useEffect(() => {
    const subscription = subscribeToRun(runId, dispatch, (error) =>
      dispatch({ type: "error", message: error.message }),
    );
    return () => subscription.close();
  }, [runId]);
  return state;
}
