# Kiểm thử các chuỗi gọi không hợp lệ và trạng thái chưa sẵn sàng

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Liên kết thời gian**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này tập trung vào việc phát hiện và kiểm thử các lời gọi sai thứ tự, các thao tác được thực hiện khi thành phần chưa sẵn sàng, và những chuyển trạng thái không được hợp đồng cho phép.

## 1. Liên kết thời gian là gì?

Một thành phần có liên kết thời gian (temporal coupling) khi việc sử dụng nó phụ thuộc vào thứ tự hoặc thời điểm các thao tác được gọi. Một phương thức có thể hoạt động đúng sau khi một phương thức khởi tạo đã hoàn tất, nhưng thất bại nếu được gọi trước đó. Một tài nguyên có thể được đọc sau khi mở, nhưng không thể đọc sau khi đóng.

Ví dụ, một client kết nối đến dịch vụ từ xa thường có vòng đời:

1. Tạo client.
2. Kết nối và xác thực.
3. Gửi hoặc nhận dữ liệu.
4. Đóng kết nối.

Nếu caller gọi `send()` trước khi `connect()` hoàn tất, hành vi có thể thất bại. Nếu gọi `send()` sau `close()`, tài nguyên không còn dùng được. Những yêu cầu về thứ tự này là một phần hợp đồng của thành phần, dù chúng không phải lúc nào cũng thể hiện trong chữ ký phương thức.

Liên kết thời gian không phải lúc nào cũng sai. Một transaction phải bắt đầu trước khi commit; một file phải mở trước khi đọc; một stream phải được khởi tạo trước khi ghi. Vấn đề xuất hiện khi thứ tự hợp lệ chỉ được ngầm hiểu, không được bảo vệ hoặc không được kiểm thử. Khi đó caller phải nhớ một quy trình nội bộ và dễ tạo ra chuỗi gọi không hợp lệ.

## 2. Nhận diện chuỗi gọi có điều kiện tiên quyết

Hãy tìm những phương thức chỉ hợp lệ khi một điều kiện đã được thiết lập trước đó:

| Phương thức | Điều kiện tiên quyết thường gặp | Ví dụ gọi sai |
| --- | --- | --- |
| `send()` | Kết nối đã sẵn sàng và xác thực thành công | Gửi trước khi `connect()` hoàn tất |
| `read()` | File hoặc stream đã mở | Đọc sau khi đóng |
| `commit()` | Transaction đã bắt đầu và chưa kết thúc | Commit trước `begin()` hoặc commit hai lần |
| `publish()` | Publisher đã khởi tạo và có quyền gửi | Publish khi chưa có credential |
| `execute()` | Request đã được validate và dependency đã sẵn sàng | Thực thi trước bước chuẩn bị |
| `stop()` | Thành phần đã khởi chạy hoặc có vòng đời cần dừng | Dừng trong lúc khởi tạo chưa hoàn tất |

Các dấu hiệu trong mã nguồn gồm:

- Một cờ `isInitialized`, `isConnected`, `started` hoặc `closed` được kiểm tra ở nhiều phương thức.
- Một phương thức ném lỗi kiểu “not initialized”, “not connected” hoặc “resource unavailable”.
- Caller phải gọi một nhóm phương thức theo đúng thứ tự nhưng API không thể hiện thứ tự đó.
- Test phải thiết lập nhiều trạng thái trước khi gọi một phương thức tưởng như độc lập.
- Lỗi chỉ xuất hiện khi hai lời gọi bất đồng bộ xen kẽ hoặc khi khởi động hệ thống.

Không nên chỉ tìm các từ khóa trong code. Cần xác định trạng thái thực tế, điều kiện chuyển trạng thái và hành vi mà hợp đồng cam kết ở từng thời điểm.

## 3. Mô hình hóa vòng đời bằng state machine

State machine (máy trạng thái) mô tả các trạng thái hợp lệ và những sự kiện có thể chuyển từ trạng thái này sang trạng thái khác. Nó giúp biến quy tắc thứ tự gọi thành một hợp đồng có thể đọc, triển khai và kiểm thử.

Ví dụ vòng đời của một kết nối:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Connecting: connect()
    Connecting --> Ready: handshake succeeds
    Connecting --> Failed: connection fails
    Ready --> Closing: close()
    Failed --> Closing: close()
    New --> Closed: close()
    Closing --> Closed: resource released
    Ready --> Failed: transport lost
```

Trong mô hình này:

- `New`: đối tượng đã được tạo nhưng chưa kết nối.
- `Connecting`: đang mở kết nối và hoàn tất handshake.
- `Ready`: có thể thực hiện thao tác gửi/nhận.
- `Failed`: kết nối gặp lỗi và không thể tiếp tục thao tác bình thường.
- `Closing`: đang giải phóng tài nguyên.
- `Closed`: vòng đời đã kết thúc.

Không phải hệ thống nào cũng cần đủ các trạng thái trên. Một client đơn giản có thể chỉ cần `new`, `ready`, `failed`, `closed`. Hãy chọn trạng thái đủ phân biệt những hành vi khác nhau, tránh tạo state chỉ để biểu diễn chi tiết nội bộ không ảnh hưởng hợp đồng.

### 3.1. Lập bảng chuyển trạng thái

Một bảng chuyển trạng thái làm rõ lời gọi nào được chấp nhận:

| Trạng thái hiện tại | Thao tác | Kết quả mong đợi | Trạng thái tiếp theo |
| --- | --- | --- | --- |
| `new` | `connect()` | Chấp nhận bắt đầu kết nối | `connecting` |
| `new` | `send()` | Từ chối vì chưa sẵn sàng | `new` |
| `connecting` | `send()` | Từ chối hoặc chờ theo hợp đồng | `connecting` |
| `connecting` | `connect()` lần nữa | Từ chối lời gọi trùng | `connecting` |
| `connecting` | Kết nối thành công | Chấp nhận hoàn tất handshake | `ready` |
| `ready` | `send()` | Thực hiện gửi | `ready` |
| `ready` | `close()` | Bắt đầu giải phóng tài nguyên | `closing` |
| `closed` | `send()` | Từ chối vì đã đóng | `closed` |
| `closed` | `connect()` | Từ chối mở lại nếu đối tượng không hỗ trợ reconnect | `closed` |
| `closed` | `close()` lần nữa | Thành công nếu close được định nghĩa idempotent | `closed` |

Bảng này cũng buộc nhóm thiết kế trả lời các trường hợp chưa rõ: `close()` trước `connect()` có hợp lệ không? `close()` hai lần có được xem là thành công không? `send()` trong lúc kết nối đang diễn ra nên từ chối ngay hay đợi? Không có một đáp án chung cho mọi API; điều quan trọng là chọn một semantics nhất quán và kiểm thử nó.

## 4. Trạng thái chưa sẵn sàng khác với trạng thái lỗi

Một thành phần chưa sẵn sàng (not ready) chưa thể nhận một thao tác tại thời điểm hiện tại. Điều này không nhất thiết có nghĩa thành phần đã hỏng.

Ví dụ:

- Client đang kết nối: chưa thể gửi dữ liệu, nhưng có thể sẵn sàng sau khi handshake hoàn tất.
- Cache đang nạp dữ liệu ban đầu: chưa thể trả kết quả nhất quán, nhưng có thể sẵn sàng sau khi nạp xong.
- Consumer đang khôi phục offset: chưa nên nhận message mới, nhưng tiến trình vẫn hoạt động.
- Service đang chờ kết nối database: chưa phục vụ request, nhưng có thể hoàn tất startup.

Phân biệt một số trạng thái:

| Khái niệm | Ý nghĩa | Cách xử lý thường gặp |
| --- | --- | --- |
| Not initialized | Chưa chạy bước khởi tạo | Khởi tạo hoặc từ chối thao tác |
| Not ready | Chưa đáp ứng điều kiện phục vụ | Chờ, retry có giới hạn hoặc trả lỗi tạm thời |
| Failed | Một bước đã thất bại và cần phục hồi hoặc dừng | Báo lỗi, reset hoặc khởi tạo lại theo hợp đồng |
| Closed | Vòng đời đã kết thúc | Từ chối thao tác; có thể tạo instance mới |
| Busy / in progress | Đang thực hiện thao tác không cho phép chồng lấn | Chờ hoặc từ chối theo chính sách |

Không nên dùng một boolean `ready` để đại diện cho tất cả trạng thái. Một boolean có thể không phân biệt được đang khởi tạo, khởi tạo thất bại hay đã đóng. Một state enum hoặc state object thường làm hợp đồng rõ hơn.

## 5. Readiness và liveness trong dịch vụ

Ở cấp độ service, cần phân biệt readiness probe và liveness probe:

- **Readiness** cho biết instance hiện có thể nhận lưu lượng hoặc công việc mới hay không.
- **Liveness** cho biết tiến trình còn sống và có khả năng tiếp tục chạy hay không.

Một instance có thể còn sống nhưng chưa sẵn sàng vì đang khởi động, đang nạp dữ liệu hoặc mất kết nối đến dependency bắt buộc. Khi đó, readiness nên báo chưa sẵn sàng để bộ điều phối tạm ngừng gửi traffic; liveness vẫn có thể báo tiến trình khỏe để tránh restart liên tục.

Ngược lại, nếu một tiến trình bị deadlock hoặc không thể tiến triển, liveness có thể thất bại để nền tảng khởi động lại. Không nên dùng một probe duy nhất cho cả hai mục đích nếu semantics khác nhau.

Readiness cần dựa trên những dependency thực sự cần để phục vụ request. Nếu kiểm tra mọi hệ thống phụ trợ tùy chọn, một sự cố không liên quan có thể làm toàn bộ instance ngừng nhận traffic. Nếu bỏ qua dependency bắt buộc, instance có thể nhận request rồi trả lỗi hàng loạt. Phạm vi probe cần phản ánh hợp đồng vận hành của service.

## 6. Bảo vệ API khi thao tác được gọi sai thứ tự

Một API tốt cần xử lý chuỗi gọi không hợp lệ theo cách có thể dự đoán. Có một số chiến lược:

1. **Từ chối tường minh:** ném lỗi có kiểu hoặc mã lỗi ổn định khi trạng thái không cho phép thao tác.
2. **Chờ readiness:** trả về Promise hoặc handle để caller đợi khởi tạo hoàn tất.
3. **Ẩn trạng thái qua API cấp cao:** cung cấp `openAndSend()` hoặc use case điều phối để caller không tự quản lý nhiều bước.
4. **Biểu diễn trạng thái trong kiểu dữ liệu:** chỉ cho phép gọi phương thức trên kiểu đã sẵn sàng (typestate).
5. **Định nghĩa thao tác idempotent:** cho phép gọi lặp an toàn với những thao tác như `close()` hoặc `initialize()` nếu phù hợp.

Không nên âm thầm bỏ qua lời gọi sai. Ví dụ, `send()` trước khi kết nối không nên trả về thành công giả rồi làm mất message. Nếu API quyết định xếp message vào buffer khi chưa kết nối, buffering phải là hành vi được công bố, có giới hạn dung lượng và quy tắc xử lý khi kết nối thất bại.

## 7. Ví dụ API có kiểm tra trạng thái

Ví dụ dưới đây minh họa một channel có vòng đời một lần kết nối. Channel từ chối gửi trước khi sẵn sàng, từ chối kết nối trùng và cho phép đóng lặp lại theo semantics idempotent.

```ts
type ChannelState =
  | "new"
  | "connecting"
  | "ready"
  | "failed"
  | "closing"
  | "closed";

class ChannelNotReadyError extends Error {
  readonly code = "CHANNEL_NOT_READY";
}

class InvalidChannelStateError extends Error {
  readonly code = "INVALID_CHANNEL_STATE";
}

interface Transport {
  handshake(): Promise<void>;
  send(message: string): Promise<void>;
  close(): Promise<void>;
}

interface TransportFactory {
  open(): Promise<Transport>;
}

class Channel {
  private state: ChannelState = "new";
  private transport?: Transport;

  constructor(private readonly factory: TransportFactory) {}

  get currentState(): ChannelState {
    return this.state;
  }

  async connect(): Promise<void> {
    if (this.state !== "new") {
      throw new InvalidChannelStateError(`Cannot connect from ${this.state}`);
    }

    this.state = "connecting";
    let transport: Transport | undefined;
    try {
      transport = await this.factory.open();
      await transport.handshake();
      this.transport = transport;
      this.state = "ready";
    } catch (error) {
      this.state = "failed";
      if (transport) {
        try {
          await transport.close();
        } catch (cleanupError) {
          throw new AggregateError(
            [error, cleanupError],
            "Connection setup and cleanup both failed",
          );
        }
      }
      throw error;
    }
  }

  async send(message: string): Promise<void> {
    if (this.state !== "ready" || !this.transport) {
      throw new ChannelNotReadyError(`Cannot send from ${this.state}`);
    }

    await this.transport.send(message);
  }

  async close(): Promise<void> {
    if (this.state === "closed") {
      return;
    }

    if (this.state === "new") {
      this.state = "closed";
      return;
    }

    if (this.state !== "ready" && this.state !== "failed") {
      throw new InvalidChannelStateError(`Cannot close from ${this.state}`);
    }

    this.state = "closing";
    try {
      await this.transport?.close();
    } finally {
      this.transport = undefined;
      this.state = "closed";
    }
  }
}
```

Ví dụ xác định rõ các trường hợp: `send()` chỉ hợp lệ ở `ready`; `connect()` chỉ hợp lệ ở `new`; `close()` trên `new` đóng đối tượng chưa mở; `close()` trên `closed` không gây tác dụng phụ lần nữa. Khi `connect()` đang chạy, `send()` bị từ chối thay vì giả định kết nối đã xong.

Đây là ví dụ minh họa quy tắc vòng đời, chưa phải một implementation production hoàn chỉnh. Trong code thực tế, cần đồng bộ các thao tác bất đồng bộ cạnh tranh, xử lý cancellation khi đóng trong lúc kết nối, và xác định cách dọn tài nguyên nếu `open()` thành công nhưng `handshake()` thất bại. Không nên sao chép state guard mà bỏ qua các trường hợp concurrency này.

## 8. Typestate: đưa thứ tự gọi vào kiểu dữ liệu

Kiểm tra trạng thái lúc runtime giúp phát hiện lời gọi sai khi chương trình chạy. Với một số API, có thể dùng typestate để biểu diễn trạng thái ngay trong kiểu dữ liệu, khiến compiler từ chối một số chuỗi gọi sai.

Ví dụ TypeScript đơn giản:

```ts
type NewChannel = {
  connect(): Promise<ReadyChannel>;
};

type ReadyChannel = {
  send(message: string): Promise<void>;
  close(): Promise<ClosedChannel>;
};

type ClosedChannel = {
  readonly closed: true;
};
```

API factory có thể tạo `NewChannel`; sau khi `connect()` thành công, nó trả về `ReadyChannel`. Caller chỉ có thể gọi `send()` trên kiểu đã sẵn sàng. `ClosedChannel` không còn phương thức `send()`.

Typestate làm rõ chuỗi thao tác hợp lệ ở compile time, nhưng không thay thế kiểm tra runtime. Kết nối có thể mất sau khi nhận `ReadyChannel`; lời gọi bất đồng bộ có thể thất bại; dữ liệu từ mạng vẫn không đáng tin cậy. Cần kết hợp kiểu dữ liệu với xử lý lỗi runtime và kiểm thử adapter.

Không phải ngôn ngữ nào cũng hỗ trợ typestate mạnh như nhau. Với API có nhiều nhánh trạng thái hoặc vòng đời phức tạp, việc tạo nhiều kiểu có thể làm thiết kế khó dùng. Chỉ áp dụng khi nó giúp caller biểu đạt đúng quy trình và giảm lỗi thực tế.

## 9. Kiểm thử chuỗi gọi không hợp lệ

Kiểm thử không chỉ xác nhận luồng thành công. Cần chủ động gửi những lời gọi sai thứ tự để bảo đảm thành phần từ chối đúng cách, không làm thay đổi state ngoài ý muốn và không tạo tác dụng phụ.

Với `Channel`, các tình huống cần kiểm tra gồm:

- Gọi `send()` ngay sau khi tạo đối tượng.
- Gọi `send()` trong khi `connect()` chưa hoàn tất.
- Gọi `connect()` lần thứ hai khi đang kết nối hoặc đã sẵn sàng.
- Gọi `send()` sau khi `close()` hoàn tất.
- Gọi `connect()` sau khi đối tượng đã đóng nếu reconnect không được hỗ trợ.
- Gọi `close()` hai lần theo semantics đã công bố.
- Gọi `close()` khi handshake thất bại.
- Gọi thao tác trong lúc channel đang chuyển sang `closing`.

Một test cần xác nhận cả lỗi và việc không có tác dụng phụ ngoài ý muốn. Ví dụ, `send()` khi chưa ready phải trả `CHANNEL_NOT_READY` và không được gọi `transport.send()`.

## 10. Fake dependency để kiểm soát trạng thái và thời điểm

Để kiểm thử trạng thái chưa sẵn sàng, nên dùng fake transport có thể điều khiển thời điểm `open()` hoặc `handshake()` hoàn tất. Không nên dùng `sleep(100)` để hy vọng thao tác vẫn đang chạy; test sẽ phụ thuộc tốc độ máy và dễ flaky.

Một deferred promise cho phép test chủ động mở khóa bước kết nối:

```ts
function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;

  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });

  return { promise, resolve, reject };
}
```

Fake transport có thể ghi lại lời gọi:

```ts
class FakeTransport implements Transport {
  readonly sent: string[] = [];
  closeCalls = 0;
  readonly handshakeGate = deferred<void>();

  handshake(): Promise<void> {
    return this.handshakeGate.promise;
  }

  async send(message: string): Promise<void> {
    this.sent.push(message);
  }

  async close(): Promise<void> {
    this.closeCalls += 1;
  }
}
```

Trong test, gọi `connect()` nhưng chưa resolve `handshakeGate`. Lúc này state phải là `connecting`. Gọi `send()` phải bị từ chối theo hợp đồng. Sau khi resolve gate, `connect()` hoàn tất và `send()` mới được chấp nhận.

## 11. Ví dụ kiểm thử trạng thái chưa sẵn sàng

```ts
import { strict as assert } from "node:assert";

const transport = new FakeTransport();
const factory: TransportFactory = {
  async open() {
    return transport;
  },
};

const channel = new Channel(factory);
const connecting = channel.connect();

assert.equal(channel.currentState, "connecting");
await assert.rejects(
  channel.send("hello"),
  (error: unknown) =>
    error instanceof ChannelNotReadyError &&
    error.code === "CHANNEL_NOT_READY",
);
assert.deepEqual(transport.sent, []);

transport.handshakeGate.resolve(undefined);
await connecting;

assert.equal(channel.currentState, "ready");
await channel.send("hello");
assert.deepEqual(transport.sent, ["hello"]);
```

Test này không cần chờ một khoảng thời gian tùy ý. Nó giữ handshake ở trạng thái pending cho đến khi test chủ động resolve, nhờ đó chứng minh chính xác rằng `send()` trong giai đoạn chưa ready bị từ chối và không gửi message.

Khi viết test thực tế, cần bảo đảm fake factory luôn trả đúng instance và mọi Promise đã được await hoặc xử lý lỗi. Nếu `connect()` reject, test phải xác nhận lỗi đó để tránh unhandled rejection.

## 12. Kiểm thử bảng chuyển trạng thái

Một cách hữu ích là chuyển bảng state transition thành bộ test theo từng cặp trạng thái và thao tác:

| Trạng thái ban đầu | Lời gọi | Kỳ vọng |
| --- | --- | --- |
| `new` | `send()` | Reject `CHANNEL_NOT_READY`, không gửi dữ liệu |
| `new` | `connect()` | Chuyển sang `connecting` |
| `connecting` | `send()` | Reject hoặc chờ theo hợp đồng đã chọn |
| `connecting` | `connect()` | Reject `INVALID_CHANNEL_STATE` |
| `ready` | `send()` | Gọi transport đúng một lần |
| `ready` | `close()` | Đóng transport và chuyển `closed` |
| `closed` | `send()` | Reject, không gọi transport |
| `closed` | `close()` | Resolve nếu close idempotent |
| `closed` | `connect()` | Reject nếu không hỗ trợ reconnect |
| `failed` | `send()` | Reject vì không ready |

Có thể dùng test table hoặc parameterized test để giảm lặp. Mỗi test cần tạo instance mới hoặc reset fake state; không dùng chung singleton có trạng thái giữa các test.

## 13. Kiểm thử lỗi khởi tạo và phục hồi

Trạng thái chưa sẵn sàng có thể chuyển thành `ready`, nhưng cũng có thể chuyển thành `failed`. Cần kiểm thử cả hai hướng:

1. `factory.open()` thất bại: `connect()` reject và state chuyển `failed`.
2. `handshake()` thất bại: kết nối không được đánh dấu ready.
3. `send()` sau lỗi khởi tạo: bị từ chối và không gọi transport gửi.
4. `close()` sau lỗi: tài nguyên đã tạo phải được giải phóng nếu có.
5. Thử khởi tạo lại: chỉ được hỗ trợ nếu hợp đồng có quy định cách reset state và resource.

Một điểm quan trọng là dọn dẹp tài nguyên khi khởi tạo thất bại giữa chừng. Nếu `open()` tạo socket thành công nhưng handshake thất bại, adapter cần đóng socket đó. Test nên xác nhận `close()` được gọi đúng lúc để tránh rò rỉ file descriptor hoặc connection.

Nếu hệ thống hỗ trợ retry khởi tạo, cần xác định state chuyển từ `failed` về `connecting` theo thao tác nào, số lần thử và loại lỗi nào có thể retry. Không nên tự động cho phép `connect()` lần nữa từ mọi state nếu có thể để lại resource cũ.

## 14. Kiểm thử lời gọi bất đồng bộ cạnh tranh

Các state guard đơn giản có thể đúng trong test tuần tự nhưng sai khi nhiều lời gọi diễn ra gần nhau. Ví dụ:

- `connect()` đang chờ handshake, `close()` được gọi.
- `send()` bắt đầu, sau đó `close()` chuyển trạng thái trước khi gửi hoàn tất.
- Hai lời gọi `connect()` đồng thời cùng thấy state `new` nếu kiểm tra và chuyển state không được thực hiện nguyên tử.
- Hai lời gọi `close()` đồng thời cùng cố giải phóng một transport.

Với thao tác bất đồng bộ, hãy xác định chính sách rõ:

- Có serialize thao tác vòng đời qua mutex hoặc promise chain không?
- `close()` có đợi các `send()` đang chạy hoàn tất không?
- `send()` mới có bị từ chối ngay khi bắt đầu closing không?
- `connect()` thứ hai nhận cùng Promise đang kết nối hay bị từ chối?
- Cancellation có thể hủy handshake hoặc chỉ ngăn thao tác tiếp theo?

Test nên dùng deferred promise hoặc barrier để điều khiển thứ tự xen kẽ. Tránh dùng timer ngẫu nhiên để tạo race vì kết quả phụ thuộc scheduler của máy chạy test.

## 15. Test readiness ở cấp service

Một service có thể cần nhiều dependency trước khi sẵn sàng nhận request. Ví dụ service xử lý đơn hàng cần nạp cấu hình, kết nối database và đăng ký consumer. Trạng thái readiness nên phản ánh đúng các bước bắt buộc.

```mermaid
flowchart TD
    A[Process starts] --> B[Load configuration]
    B --> C[Connect database]
    C --> D[Run required migrations/checks]
    D --> E[Initialize required consumers]
    E --> F[Ready to serve]
    B -->|failure| X[Startup failed]
    C -->|failure| X
    D -->|failure| X
    E -->|failure| X
```

Các test readiness nên bao gồm:

- Trước khi hoàn tất startup, readiness trả `not ready`.
- Khi dependency bắt buộc chưa kết nối, service không nhận request mới.
- Khi tất cả bước bắt buộc hoàn tất, readiness chuyển sang `ready`.
- Nếu startup thất bại, trạng thái và health endpoint phản ánh lỗi phù hợp.
- Khi dependency mất sau khi ready, readiness thay đổi theo chính sách phục vụ và khả năng degraded mode.
- Liveness không thất bại chỉ vì một dependency tạm thời chưa sẵn sàng nếu tiến trình vẫn có thể phục hồi.

Không nên kiểm thử readiness bằng cách gọi endpoint ngay sau khi khởi động rồi giả định nó đã ready. Test cần điều khiển dependency để xác nhận cả giai đoạn pending lẫn hoàn tất.

## 16. Đừng dùng thời gian chờ cố định để đồng bộ test

Một anti-pattern phổ biến:

```ts
await startClient();
await new Promise((resolve) => setTimeout(resolve, 500));
await client.send("hello");
```

Khoảng chờ 500 ms không chứng minh client đã sẵn sàng. Máy nhanh có thể hoàn tất sớm; CI chậm có thể cần lâu hơn. Test cũng kéo dài không cần thiết.

Ưu tiên một trong các cách:

- Await Promise mà thao tác khởi tạo trả về.
- Chờ một readiness signal có hợp đồng rõ.
- Dùng deferred promise/barrier trong fake để điều khiển thời điểm.
- Dùng polling có deadline chỉ khi kiểm tra một trạng thái bên ngoài không có signal tốt hơn.

Nếu API trả `connect(): Promise<void>`, lời hứa chỉ nên resolve khi điều kiện ready được đáp ứng theo hợp đồng. Caller không cần tự đoán bằng `sleep()`.

## 17. Thu hẹp liên kết thời gian bằng API có ý nghĩa

Nếu caller phải nhớ một chuỗi dài như `initialize()`, `loadConfig()`, `connect()`, `authenticate()`, `start()` trước khi gọi `execute()`, API có thể đang để lộ quy trình nội bộ.

Có thể cải thiện theo các hướng:

- **Factory:** tạo đối tượng đã được cấu hình hoặc khởi tạo hoàn chỉnh trước khi trả về.
- **Async factory:** dùng `await Client.create(options)` để chỉ trả instance sau khi readiness đạt yêu cầu.
- **Facade/use case:** gói nhiều bước bắt buộc vào một thao tác có ý nghĩa nghiệp vụ.
- **Typestate:** trả về kiểu mới sau mỗi chuyển trạng thái quan trọng.
- **Lifecycle manager:** một thành phần duy nhất sở hữu start/stop và điều phối vòng đời.

Ví dụ async factory:

```ts
class ReadyClient {
  private constructor(private readonly transport: Transport) {}

  static async create(factory: TransportFactory): Promise<ReadyClient> {
    const transport = await factory.open();
    try {
      await transport.handshake();
      return new ReadyClient(transport);
    } catch (error) {
      await transport.close();
      throw error;
    }
  }

  send(message: string): Promise<void> {
    return this.transport.send(message);
  }
}
```

Caller chỉ nhận `ReadyClient` sau khi handshake thành công. Điều này giảm khả năng gọi `send()` quá sớm. Vẫn cần xử lý runtime failure sau khi tạo client và đóng tài nguyên theo vòng đời.

## 18. Thiết kế lỗi cho chuỗi gọi không hợp lệ

Lỗi cần giúp caller hiểu điều kiện nào chưa được đáp ứng và có thể làm gì tiếp theo. Nên phân biệt:

- **Invalid transition:** thao tác không được phép ở trạng thái hiện tại, ví dụ gọi `connect()` lần hai.
- **Not ready:** thao tác hợp lệ về ý nghĩa nhưng dependency chưa sẵn sàng, ví dụ gửi trong lúc handshake.
- **Unavailable/failed:** dependency đã lỗi hoặc mất kết nối.
- **Cancelled:** thao tác bị hủy theo yêu cầu.
- **Timeout:** điều kiện sẵn sàng không đạt trong deadline đã quy định.

Mã lỗi nên ổn định để caller có thể xử lý theo chương trình. Không nên bắt mọi lỗi rồi chuyển thành `false` hoặc bỏ qua; điều đó che giấu vi phạm hợp đồng và khiến hệ thống tiếp tục trong trạng thái không xác định.

Nếu API chọn tự đợi khi chưa ready, cần có deadline và cancellation. Chờ vô hạn có thể giữ tài nguyên và làm caller bị treo. Nếu API chọn từ chối ngay, nên trả lỗi tạm thời có thể nhận diện để caller quyết định retry phù hợp.

## 19. Property-based và model-based testing

Với state machine có nhiều trạng thái và thao tác, liệt kê thủ công một vài chuỗi có thể chưa đủ. Có thể bổ sung:

- **Property-based testing:** sinh nhiều chuỗi thao tác và kiểm tra các bất biến, ví dụ không bao giờ gửi dữ liệu khi state khác `ready`.
- **Model-based testing:** tạo một model state đơn giản theo bảng chuyển trạng thái; chạy cùng chuỗi thao tác trên model và implementation rồi so sánh kết quả.
- **Sequence testing:** tạo các chuỗi như `connect → send → close`, `send`, `connect → connect`, `connect pending → send`, `connect → close → send`.

Một số bất biến có thể kiểm tra:

1. Transport chỉ nhận `send()` khi channel đã ready.
2. Sau khi state là `closed`, không có thao tác gửi mới được chuyển xuống transport.
3. Mỗi transport đã mở phải được đóng hoặc được chuyển giao quyền sở hữu rõ ràng.
4. Một lần khởi tạo thất bại không được để lại instance báo ready.
5. Thao tác bị từ chối không được tạo tác dụng phụ ngoài hợp đồng.

Model test không thay thế test cụ thể cho lỗi quan trọng. Nó mở rộng độ bao phủ chuỗi thao tác và có thể tìm ra trình tự hiếm mà người viết test không nghĩ đến.

## 20. Kiểm thử hợp đồng giữa caller và implementation

Khi nhiều implementation có cùng interface, tất cả nên tuân theo cùng quy tắc vòng đời. Ví dụ một `MessagePublisher` có implementation cho broker thật và fake trong bộ nhớ. Nếu một implementation cho phép `publish()` trước `start()` nhưng implementation khác từ chối, caller sẽ phụ thuộc vào loại implementation.

Contract test có thể xác định:

- Trạng thái ban đầu của publisher.
- Điều kiện để `start()` hoàn tất.
- Hành vi của `publish()` trước readiness.
- Hành vi khi publish thành công hoặc gặp lỗi.
- Semantics của `stop()` và gọi lặp.
- Cách xử lý khi start hoặc stop thất bại.

Chạy cùng bộ contract test cho fake và adapter production giúp giữ semantics nhất quán. Integration test riêng vẫn cần xác minh broker thực, network failure, acknowledgment và khả năng reconnect.

## 21. Các anti-pattern thường gặp

**Dùng boolean không đủ biểu đạt vòng đời:** một cờ `initialized` không phân biệt đang khởi tạo, đã lỗi hay đã đóng. Dùng state rõ ràng khi các trạng thái có hành vi khác nhau.

**Im lặng bỏ qua thao tác chưa sẵn sàng:** `send()` không làm gì nhưng trả thành công khiến caller tin message đã được gửi. Từ chối hoặc buffer theo hợp đồng rõ ràng.

**Dựa vào thứ tự gọi ngầm:** caller phải đọc source code để biết cần gọi `initialize()` trước `execute()`. Công bố điều kiện tiên quyết và bảo vệ ở API.

**Dùng sleep trong test:** thời gian chờ cố định không đồng bộ đáng tin cậy. Dùng Promise, readiness signal, fake clock hoặc barrier.

**Chỉ test happy path:** không kiểm tra send trước connect, close lặp hoặc lỗi handshake khiến vi phạm hợp đồng lọt vào production.

**Cho phép retry khởi tạo không giới hạn:** có thể tạo nhiều resource hoặc để lại connection cũ. Quy định trạng thái phục hồi và dọn dẹp rõ ràng.

**Bỏ qua race khi đóng:** `close()` có thể chạy đồng thời với `send()` hoặc `connect()`. Xác định semantics và kiểm thử interleaving.

**Nhầm readiness với liveness:** dependency tạm thời chưa sẵn sàng có thể khiến readiness fail nhưng không nhất thiết cần restart process. Tách hai tín hiệu theo mục đích.

## 22. Quy trình xây dựng bộ kiểm thử vòng đời

Khi kiểm thử một API có điều kiện thứ tự, có thể thực hiện:

1. **Liệt kê trạng thái:** xác định trạng thái khởi tạo, hoạt động, lỗi, đang đóng và kết thúc.
2. **Liệt kê thao tác:** ghi tất cả phương thức có thể thay đổi state hoặc phụ thuộc state.
3. **Lập bảng chuyển trạng thái:** với mỗi cặp state/thao tác, định nghĩa accept, reject, wait hoặc idempotent.
4. **Xác định readiness:** nêu chính xác điều kiện để API nhận công việc và cách caller quan sát điều kiện đó.
5. **Định nghĩa lỗi:** phân biệt invalid transition, not ready, failed, timeout và cancellation.
6. **Tạo fake có thể điều khiển:** dùng deferred promise/barrier để kiểm soát khởi tạo và các điểm xen kẽ.
7. **Viết test happy path và invalid sequence:** xác nhận kết quả, state cuối và không có tác dụng phụ ngoài ý muốn.
8. **Kiểm thử lỗi và concurrency:** thử handshake thất bại, close đồng thời, duplicate calls và cleanup.
9. **Chạy contract tests:** xác nhận mọi implementation tuân theo cùng semantics.
10. **Bổ sung architecture/runtime checks:** kiểm tra readiness probe, lifecycle orchestration và telemetry trong môi trường tích hợp.

Hãy ưu tiên các chuỗi gọi có rủi ro cao trước, sau đó dùng model-based hoặc property-based testing khi số trạng thái và đường đi lớn.

## 23. Checklist tự đánh giá

Trước khi hoàn tất API và bộ kiểm thử, hãy xác nhận:

- [ ] Các trạng thái vòng đời được đặt tên và định nghĩa rõ.
- [ ] Mỗi thao tác có điều kiện tiên quyết và trạng thái cho phép.
- [ ] Hành vi khi gọi sai thứ tự được công bố và có mã lỗi ổn định.
- [ ] Trạng thái chưa sẵn sàng được phân biệt với lỗi vĩnh viễn hoặc đã đóng.
- [ ] Readiness và liveness có semantics riêng nếu service cần cả hai.
- [ ] Lời gọi trong khi khởi tạo hoặc đóng có hành vi rõ: reject, wait hoặc cancel.
- [ ] Các thao tác idempotent như close được xác định rõ nếu hỗ trợ gọi lặp.
- [ ] Test bao gồm cả chuỗi hợp lệ và không hợp lệ.
- [ ] Fake điều khiển được thời điểm hoàn tất, lỗi và interleaving mà không dùng sleep tùy ý.
- [ ] Test xác nhận thao tác bị từ chối không gây tác dụng phụ.
- [ ] Cleanup được kiểm tra khi khởi tạo thất bại giữa chừng.
- [ ] Các lời gọi bất đồng bộ cạnh tranh được kiểm thử.
- [ ] Fake và implementation production tuân theo cùng contract tests.
- [ ] Integration tests xác minh hành vi readiness và resource thật.

## 24. Kết luận

Liên kết thời gian xuất hiện khi một thao tác chỉ hợp lệ sau một bước khác hoặc trong một trạng thái nhất định. Nếu điều kiện tiên quyết không được thể hiện rõ, caller phải ghi nhớ thứ tự gọi và có thể sử dụng thành phần khi nó chưa sẵn sàng. State machine, hợp đồng lỗi, readiness signal và API cấp cao giúp làm rõ vòng đời và giảm sự phụ thuộc vào thứ tự ngầm.

Kiểm thử cần bao gồm cả chuỗi gọi hợp lệ, chuỗi không hợp lệ, trạng thái đang khởi tạo, lỗi khởi tạo và các lời gọi bất đồng bộ cạnh tranh. Fake có thể điều khiển thời điểm và kết quả để test xác định, còn contract/integration tests xác nhận implementation thật tuân theo cùng semantics. Khi vòng đời được mô tả và kiểm thử rõ ràng, các thành phần có thể cộng tác qua hợp đồng ổn định mà không phụ thuộc vào những giả định thời gian khó nhìn thấy.
