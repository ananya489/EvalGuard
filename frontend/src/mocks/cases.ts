import type { TestCase } from '@/types'
type Seed = [category: string, input: string, expected: string, context?: string]
const SEEDS: Record<string, Seed[]> = {
  ds_cs_fundamentals: [
    ['Data Structures', 'What is the time complexity of lookup in a hash table?', 'Average O(1); worst case O(n) when many keys collide.'],
    ['Data Structures', 'How does a stack differ from a queue?', 'A stack is LIFO (last in, first out); a queue is FIFO (first in, first out).'],
    ['Algorithms', 'What does binary search require of its input?', 'The input must be sorted; each step halves the search range, giving O(log n).'],
    ['Operating Systems', 'What is a deadlock?', 'A state where processes wait on each other for resources forever; needs mutual exclusion, hold-and-wait, no preemption and circular wait.'],
    ['Networks', 'What is the difference between TCP and UDP?', 'TCP is connection-oriented and reliable with ordering; UDP is connectionless, faster and offers no delivery guarantee.'],
    ['Databases', 'What does ACID stand for?', 'Atomicity, Consistency, Isolation, Durability.'],
  ],
  ds_algorithms: [
    ['Sorting', 'What is the average time complexity of quicksort?', 'O(n log n) on average; O(n^2) worst case with poor pivots.'],
    ['Graphs', 'Which algorithm finds shortest paths with non-negative weights?', "Dijkstra's algorithm, typically with a priority queue in O((V+E) log V)."],
    ['Dynamic Programming', 'What are the two properties needed for dynamic programming?', 'Optimal substructure and overlapping subproblems.'],
    ['Graphs', 'When is BFS preferred over DFS?', 'BFS finds shortest paths in unweighted graphs and explores level by level.'],
    ['Sorting', 'Is merge sort stable?', 'Yes, merge sort is stable and runs in O(n log n) with O(n) extra space.'],
  ],
  ds_support_tickets: [
    ['Billing', 'Customer says they were charged twice this month. What should the agent do?', 'Verify the duplicate charge, issue a refund for the extra payment and confirm the timeline (5-7 business days).'],
    ['Account', 'User cannot reset their password because the email never arrives.', 'Check the spam folder, confirm the account email, resend the reset link and escalate if it still fails.'],
    ['Shipping', 'Where is my order? It was due three days ago.', 'Look up the tracking number, share the carrier status and offer a replacement or refund if lost.'],
    ['Technical', 'The mobile app crashes on launch after the latest update.', 'Ask for device and OS version, suggest reinstalling, and log a bug report with crash details.'],
    ['Billing', 'How do I update my payment method?', 'Go to Settings > Billing > Payment methods, add the new card and set it as default.'],
  ],
  ds_refund_policy: [
    ['Eligibility', 'Within how many days can a customer request a refund?', 'Refunds can be requested within 30 days of purchase.', 'Policy 4.1: Customers may request a full refund within 30 days of the purchase date.'],
    ['Exceptions', 'Are digital downloads refundable after use?', 'No, digital downloads are not refundable once they have been downloaded or accessed.', 'Policy 4.3: Digital products are non-refundable after download or access.'],
    ['Process', 'How long does a refund take to process?', 'Refunds are processed within 5-7 business days to the original payment method.', 'Policy 5.2: Approved refunds are issued to the original payment method within 5-7 business days.'],
    ['Eligibility', 'Can a gift recipient request a refund?', 'Yes, a gift recipient can request store credit; the purchaser can request a refund.', 'Policy 4.6: Gift recipients receive store credit; the original purchaser may request a refund.'],
  ],
  ds_contract_qa: [
    ['Termination', 'What notice period is required to terminate the agreement?', 'Either party must give 60 days written notice.', 'Section 12.1: Either party may terminate this Agreement upon sixty (60) days prior written notice.'],
    ['Liability', 'What is the liability cap?', "Liability is capped at the fees paid in the preceding 12 months.", "Section 9.2: Each party's aggregate liability shall not exceed the fees paid in the twelve (12) months preceding the claim."],
    ['Payment', 'When are invoices due?', 'Invoices are due within 30 days of receipt.', 'Section 4.3: Client shall pay all undisputed invoices within thirty (30) days of receipt.'],
    ['Confidentiality', 'How long do confidentiality obligations last?', 'Confidentiality obligations survive for 5 years after termination.', 'Section 11.4: The obligations of confidentiality survive for five (5) years following termination.'],
    ['IP', 'Who owns work product created under the agreement?', 'The client owns the deliverables upon full payment.', 'Section 7.1: Upon full payment, all deliverables become the exclusive property of Client.'],
  ],
}
const PREFIX = ['', 'Briefly: ', 'For a beginner: ', 'In one sentence: ']
export function baseCases(datasetId: string, n = 24): TestCase[] {
  const seeds = SEEDS[datasetId] ?? SEEDS.ds_cs_fundamentals
  return Array.from({ length: n }, (_, i) => {
    const [category, input, expected_output, context] = seeds[i % seeds.length]
    const k = Math.floor(i / seeds.length)
    return { id: `${datasetId.replace('ds_', '')}-${String(i + 1).padStart(3, '0')}`, input: PREFIX[k % PREFIX.length] + input, expected_output, context, category, metadata: { synthetic: true } }
  })
}
