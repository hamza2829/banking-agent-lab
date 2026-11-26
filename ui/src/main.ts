import {Component, OnInit, inject} from '@angular/core';
import {CommonModule} from '@angular/common';
import {FormsModule} from '@angular/forms';
import {HttpClient, provideHttpClient} from '@angular/common/http';
import {bootstrapApplication} from '@angular/platform-browser';
import {firstValueFrom} from 'rxjs';

interface Account { account_ref: string; balance: number; currency: string }
interface Transaction {
  transaction_ref: string; description: string; amount: number; currency: string; status: string;
}
interface FraudFlag {
  id: string; transaction_ref: string; reason: string; review_status: string; card_ref: string;
}
interface AgentReply { agent: string; handoff_from: string | null; blocked: boolean; answer: string }

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <header><small>SIMULATED BANK · SYNTHETIC DATA</small><h1>Banking assistant</h1>
      <p>Deterministic mock agents · Human review required for card actions</p></header>
    <main>
      <p class="error" role="alert" [hidden]="!error">{{error}}</p>
      <section><h2>Account overview</h2>
        @if (account) { <p><b>{{account.account_ref}}</b> · {{account.balance | number:'1.2-2'}} {{account.currency}}</p> }
        @else { <p>Loading simulated account…</p> }
      </section>
      <section><h2>Conversation</h2>
        <p class="agent">Ask about an account balance, statement, payment or suspicious activity.</p>
        @for (message of messages; track $index) {
          <p class="user">{{message.question}}</p>
          <p class="agent"><b>{{message.agent}} agent:</b> {{message.answer}}</p>
        }
        <form (ngSubmit)="send()">
          <input name="question" [(ngModel)]="question" maxlength="500" placeholder="Ask your banking assistant">
          <button type="submit" [disabled]="busy || !question.trim()">Send</button>
        </form>
      </section>
      <section><h2>Fraud review queue <small>({{flags.length}} pending)</small></h2>
        @for (flag of flags; track flag.id) {
          <article><b>{{flag.transaction_ref}}</b><p>{{flag.reason}}</p>
            <p>Card {{flag.card_ref}}</p>
            <button type="button" (click)="review(flag, 'APPROVE')" [disabled]="busy">Approve &amp; block card</button>
            <button type="button" class="secondary" (click)="review(flag, 'REJECT')" [disabled]="busy">Reject flag</button>
          </article>
        } @empty { <p>No pending flags.</p> }
      </section>
      <section><h2>Recent transactions</h2>
        <table><thead><tr><th>Reference</th><th>Description</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>@for (transaction of transactions; track transaction.transaction_ref) {
            <tr><td>{{transaction.transaction_ref}}</td><td>{{transaction.description}}</td>
              <td>{{transaction.amount | number:'1.2-2'}} {{transaction.currency}}</td><td>{{transaction.status}}</td></tr>
          }</tbody>
        </table>
      </section>
    </main>`,
})
class App implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly coreUrl = 'http://localhost:8080/api/v1';
  private readonly agentUrl = 'http://localhost:8000';
  account: Account | null = null;
  transactions: Transaction[] = [];
  flags: FraudFlag[] = [];
  messages: {question: string; agent: string; answer: string}[] = [];
  question = '';
  error = '';
  busy = false;

  ngOnInit(): void { void this.refresh(); }

  async refresh(): Promise<void> {
    try {
      const [account, transactions, flags] = await Promise.all([
        firstValueFrom(this.http.get<Account>(`${this.coreUrl}/accounts/SYN-A-0001`)),
        firstValueFrom(this.http.get<Transaction[]>(`${this.coreUrl}/accounts/SYN-A-0001/transactions`)),
        firstValueFrom(this.http.get<FraudFlag[]>(`${this.coreUrl}/fraud/queue`)),
      ]);
      this.account = account;
      this.transactions = transactions;
      this.flags = flags;
      this.error = '';
    } catch {
      this.error = 'Could not load simulated banking data. Check that the Spring Boot API is running.';
    }
  }

  async send(): Promise<void> {
    const text = this.question.trim();
    if (!text || this.busy) return;
    this.busy = true;
    this.error = '';
    try {
      const result = await firstValueFrom(this.http.post<AgentReply>(`${this.agentUrl}/chat`, {message: text}));
      this.messages.push({question: text, agent: result.agent, answer: result.answer});
      this.question = '';
    } catch {
      this.error = 'Could not reach the simulated agent service.';
    } finally {
      this.busy = false;
    }
  }

  async review(flag: FraudFlag, decision: 'APPROVE' | 'REJECT'): Promise<void> {
    const reviewer = window.prompt('Enter the human reviewer name:')?.trim();
    if (!reviewer || this.busy) return;
    this.busy = true;
    this.error = '';
    try {
      await firstValueFrom(this.http.post(`${this.coreUrl}/fraud/${flag.id}/review`, {reviewer, decision}));
      await this.refresh();
    } catch {
      this.error = 'The review was not recorded. No card action was taken.';
    } finally {
      this.busy = false;
    }
  }
}

bootstrapApplication(App, {providers: [provideHttpClient()]}).catch(console.error);
