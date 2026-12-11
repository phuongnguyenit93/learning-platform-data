# Kiểm thử lỗi, thời gian và dữ liệu không hợp lệ tại ranh giới

Một thành phần thường hoạt động với dữ liệu và dependency mà nó kiểm soát. Rủi ro tăng lên ở ranh giới: request từ người dùng có thể thiếu trường, dịch vụ bên ngoài có thể timeout, message có thể đến trễ, đồng hồ có thể lệch hoặc response có thể sai định dạng. Nếu chỉ kiểm thử đường đi thành công với dữ liệu hợp lệ, hệ thống có thể vẫn thất bại khi cộng tác với thế giới bên ngoài.

**Kiểm thử ranh giới (boundary testing)** xác minh một thành phần phản ứng đúng khi dữ liệu, kết quả hoặc điều kiện vận hành đi qua hợp đồng công khai của nó. Với thiết kế liên kết lỏng, các bài kiểm thử này giúp chứng minh consumer và provider hiểu cùng một hợp đồng, lỗi được biểu diễn có ý nghĩa và chi tiết không đáng tin cậy được kiểm tra trước khi đi vào logic nội bộ.

Bài học tập trung vào ba nhóm tình huống cần kiểm thử tại ranh giới: **lỗi**, **thời gian** và **dữ liệu không hợp lệ**. Mục tiêu là kiểm tra hành vi có thể quan sát được, giữ quyền sở hữu lỗi và dữ liệu ở đúng thành phần, đồng thời tránh để test phụ thuộc vào mạng thật, đồng hồ thật hoặc chi tiết triển khai không thuộc hợp đồng.

## 1. Ranh giới là nơi giả định cần được kiểm chứng

Một ranh giới là nơi một thành phần trao đổi dữ liệu hoặc điều khiển với một thành phần khác. Những ranh giới phổ biến gồm:

- HTTP/API nhận request từ client.
- Message consumer nhận event hoặc command từ broker.
- Repository đọc dữ liệu từ database.
- Adapter gọi SDK hoặc dịch vụ của nhà cung cấp.
- File importer đọc tệp do người dùng hoặc hệ thống khác tạo.
- Module nội bộ gọi public interface của module khác.
- Scheduler hoặc worker nhận thời điểm chạy, deadline hay lease.

Ví dụ, Checkout nhận một yêu cầu thanh toán và gọi PaymentGateway. Checkout có thể tin vào hợp đồng PaymentGateway, nhưng không thể mặc định mạng luôn sẵn sàng hoặc provider luôn trả dữ liệu đúng. Adapter chịu trách nhiệm chuyển đổi response bên ngoài thành kết quả nội bộ. Các test cần kiểm tra cả hai phía:

~~~text
HTTP Request
     |
     v
[Request boundary]
     |
     v
Checkout use case -----> PaymentGateway port
                              |
                              v
                       [SDK/API boundary]
                              |
                              v
                       Payment provider
~~~

Mỗi ranh giới có thể thất bại theo cách khác nhau. HTTP có thể nhận JSON sai cấu trúc; database có thể mất kết nối; provider có thể trả từ chối nghiệp vụ; message có thể bị giao lặp; clock có thể làm một reservation hết hạn. Không nên gom mọi trường hợp thành một test chung tên handles errors.

Hãy xác định hợp đồng tại từng ranh giới, các dữ liệu được chấp nhận, kết quả có thể xảy ra và trách nhiệm xử lý khi điều kiện không đáp ứng.

## 2. Kiểm thử hợp đồng thay vì chi tiết triển khai

Một test ranh giới tốt xác nhận điều consumer có quyền dựa vào:

- Hình dạng và ý nghĩa của request.
- Các trường bắt buộc, tùy chọn và giá trị mặc định.
- Các kết quả thành công, từ chối và lỗi.
- Quy tắc về thời gian, thứ tự, timeout và idempotency.
- Những dữ liệu nào được công bố hoặc giữ riêng.
- Cách xử lý giá trị không biết hoặc phiên bản message mới.

Ví dụ, consumer của PaymentGateway cần biết khi thanh toán được chấp nhận, bị từ chối hoặc chưa xác định. Nó không cần biết adapter gọi method nào của SDK hay dùng thư viện HTTP nào.

~~~ts
type PaymentOutcome =
  | { status: "authorized"; paymentId: string }
  | { status: "declined"; reason: "invalid-method" | "not-permitted" }
  | { status: "unknown"; reference: string };

interface PaymentGateway {
  authorize(command: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<PaymentOutcome>;
}
~~~

Test của Checkout nên kiểm tra cách use case xử lý từng kết quả công khai. Test của adapter kiểm tra việc ánh xạ response provider sang PaymentOutcome. Cách chia này giúp thay SDK hoặc fake implementation mà không phải viết lại toàn bộ test nghiệp vụ.

Tránh test các chi tiết như tên biến private, số lần gọi helper nội bộ hoặc thứ tự gọi những hàm không nằm trong hợp đồng. Nếu một thứ tự gọi là điều kiện nghiệp vụ, hãy thể hiện nó qua kết quả, trạng thái hoặc contract rõ ràng rồi kiểm thử điều đó.

## 3. Xác định dữ liệu không hợp lệ tại điểm vào

Dữ liệu bên ngoài phải được xem là không đáng tin cậy cho đến khi được kiểm tra. JSON có thể hợp lệ về cú pháp nhưng sai về cấu trúc hoặc ngữ nghĩa.

Ví dụ request tạo đơn:

~~~json
{
  "customerId": "C-102",
  "items": [
    { "productId": "P-7", "quantity": 2 }
  ],
  "currency": "VND"
}
~~~

Các lỗi có thể gặp:
- Thiếu customerId hoặc items.
- items là chuỗi thay vì mảng.
- quantity là số âm, bằng 0 hoặc vượt giới hạn.
- productId chỉ chứa khoảng trắng.
- currency là mã không được hỗ trợ.
- Có trường lạ mà hợp đồng không cho phép.
- Dữ liệu đúng kiểu nhưng vi phạm quy tắc nghiệp vụ, ví dụ khách hàng không được phép đặt mặt hàng đó.

Cần phân biệt ba lớp:

1. **Lỗi cú pháp/parse:** payload không thể đọc thành định dạng dự kiến, chẳng hạn JSON hỏng.
2. **Lỗi cấu trúc:** payload parse được nhưng thiếu trường, sai kiểu hoặc sai hình dạng.
3. **Lỗi ngữ nghĩa/nghiệp vụ:** dữ liệu có cấu trúc hợp lệ nhưng không thỏa điều kiện của miền nghiệp vụ.

Mỗi lớp có thể có response hoặc kết quả khác nhau. Không nên để lỗi parse thành lỗi 500 không rõ nguyên nhân, cũng không nên coi mọi dữ liệu hợp lệ về kiểu là hợp lệ về nghiệp vụ.

## 4. Kiểm tra kiểu, giới hạn và quy tắc ngữ nghĩa

Validation tại ranh giới cần kiểm tra nhiều hơn sự tồn tại của trường.

| Nhóm kiểm tra | Ví dụ | Hành vi cần xác định |
|---|---|---|
| Bắt buộc | orderId phải có | Từ chối nếu thiếu |
| Kiểu | quantity phải là số nguyên | Từ chối kiểu không tương thích |
| Miền giá trị | quantity lớn hơn 0 | Từ chối 0 hoặc số âm |
| Độ dài | Tên tối đa 120 ký tự | Từ chối hoặc áp dụng quy tắc giới hạn đã công bố |
| Định dạng | Email, UUID, mã tiền tệ | Parse và kiểm tra định dạng |
| Quan hệ giữa trường | endAt phải sau startAt | Từ chối tổ hợp mâu thuẫn |
| Quyền truy cập | Customer chỉ thao tác đơn của mình | Từ chối theo chính sách authorization |
| Trạng thái | Chỉ đơn ở trạng thái pending mới được xác nhận | Từ chối chuyển trạng thái không hợp lệ |

Ví dụ hàm parse command:

~~~ts
type CreateItemCommand = Readonly<{
  productId: string;
  quantity: number;
}>;

type ValidationIssue = Readonly<{
  field: string;
  code: string;
}>;

type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;

function parseCreateItem(input: unknown): ParseResult<CreateItemCommand> {
  if (typeof input !== "object" || input === null) {
    return {
      ok: false,
      issues: [{ field: "$", code: "object-required" }]
    };
  }

  const record = input as Record<string, unknown>;
  const issues: ValidationIssue[] = [];

  if (typeof record.productId !== "string" || record.productId.trim() === "") {
    issues.push({ field: "productId", code: "non-empty-string-required" });
  }

  if (
    typeof record.quantity !== "number" ||
    !Number.isInteger(record.quantity) ||
    record.quantity < 1 ||
    record.quantity > 100
  ) {
    issues.push({ field: "quantity", code: "integer-out-of-range" });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      productId: (record.productId as string).trim(),
      quantity: record.quantity as number
    }
  };
}
~~~

Hàm minh họa một parser nhỏ, không phải schema validation tổng quát. Trong ứng dụng thực tế có thể dùng thư viện schema, nhưng hợp đồng vẫn cần xác định rõ kiểu, giới hạn và semantics. Không nên ép kiểu trước rồi giả định dữ liệu đúng; type assertion không xác thực input runtime.

## 5. Kiểm thử ranh giới với dữ liệu sai hình dạng

Một bộ test parser nên có trường hợp hợp lệ và các dạng dữ liệu sai. Kiểm tra cả loại lỗi và field liên quan để consumer có thể phản hồi nhất quán.

~~~ts
describe("parseCreateItem", () => {
  it("accepts a valid command", () => {
    expect(parseCreateItem({
      productId: " P-7 ",
      quantity: 2
    })).toEqual({
      ok: true,
      value: { productId: "P-7", quantity: 2 }
    });
  });

  it.each([
    [null, "object-required"],
    ["text", "object-required"],
    [{ productId: "", quantity: 1 }, "non-empty-string-required"],
    [{ productId: "P-7", quantity: 0 }, "integer-out-of-range"],
    [{ productId: "P-7", quantity: 1.5 }, "integer-out-of-range"],
    [{ productId: "P-7", quantity: 101 }, "integer-out-of-range"]
  ])("rejects invalid input %#", (input, expectedCode) => {
    const result = parseCreateItem(input);

    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.issues.map(issue => issue.code)).toContain(expectedCode);
    }
  });
});
~~~

Ngoài các ví dụ cụ thể, nên kiểm tra:
- Trường bắt buộc bị thiếu.
- null khác với trường không tồn tại.
- Sai kiểu: string thay cho number, object thay cho array.
- Chuỗi rỗng, chỉ có khoảng trắng hoặc quá dài.
- Số âm, số 0, số thập phân, NaN và giá trị vượt giới hạn.
- Enum không biết hoặc sai chữ hoa/chữ thường theo hợp đồng.
- Ngày không parse được, ngày không tồn tại và timezone không hợp lệ.
- Mảng rỗng, quá lớn, có phần tử trùng hoặc phần tử sai.
- Trường lạ và dữ liệu nested sâu bất thường.

Không cần viết một test riêng cho mọi giá trị có thể có. Chọn các lớp biên của miền giá trị và các trường hợp đại diện cho mỗi quy tắc.

## 6. Từ chối, chuẩn hóa hay bỏ qua dữ liệu?

Không phải mọi dữ liệu hơi khác chuẩn đều phải bị từ chối. Hợp đồng cần nói rõ trường hợp nào được chuẩn hóa và trường hợp nào phải reject.

Ví dụ:
- Trim khoảng trắng đầu/cuối của mã định danh có thể phù hợp nếu hợp đồng quy định.
- Chuẩn hóa email về dạng so sánh không nên tự ý đổi semantics của hệ thống định danh.
- Chuyển currency sang chữ hoa có thể phù hợp nếu mã được xác thực theo danh sách hỗ trợ.
- Không nên âm thầm thay số lượng âm bằng 1.
- Không nên bỏ qua một trường sai khiến consumer nghĩ toàn bộ command đã được xử lý.
- Không nên tự sửa ngày sai thành ngày gần nhất nếu không có quy tắc nghiệp vụ.

Một nguyên tắc hữu ích: **chuẩn hóa chỉ khi phép biến đổi được công bố, xác định và không làm thay đổi ý nghĩa của yêu cầu**. Nếu dữ liệu không thể được diễn giải an toàn, hãy từ chối với lỗi có cấu trúc.

Với trường không biết, chính sách phụ thuộc loại hợp đồng. Một consumer có thể bỏ qua trường mới trong response để hỗ trợ tương thích; một command nhạy cảm có thể từ chối trường không được hỗ trợ để tránh hiểu sai. Hãy kiểm thử đúng chính sách đã chọn thay vì áp dụng một quy tắc chung cho mọi payload.

## 7. Kiểm thử lỗi ở outbound boundary

Một adapter gọi dịch vụ bên ngoài cần kiểm thử các phản hồi và lỗi mà consumer có thể quan sát.

Các trường hợp điển hình:
- Provider trả thành công với response hợp lệ.
- Provider trả từ chối nghiệp vụ.
- Provider trả 400 do request không hợp lệ.
- Provider trả 401/403 do credential hoặc quyền.
- Provider trả 404 hoặc resource không tồn tại.
- Provider trả 409 do xung đột hoặc trạng thái đã thay đổi.
- Provider trả 429 và có thể cung cấp Retry-After.
- Provider trả 5xx.
- Kết nối bị từ chối, DNS lỗi hoặc TLS thất bại.
- Request timeout trước khi nhận response.
- Response body rỗng, JSON sai hoặc schema mới không được hỗ trợ.

Adapter cần chuyển các trường hợp này thành hợp đồng nội bộ. Test nên xác nhận consumer không phải bắt exception của SDK hoặc tự parse status code HTTP.

~~~ts
it("maps provider rate limiting to a retryable integration failure", async () => {
  const provider = new FakePaymentProvider({
    respondWith: { kind: "http-error", status: 429 }
  });
  const gateway = new PaymentAdapter(provider);

  await expect(gateway.authorize(validPaymentCommand))
    .rejects.toBeInstanceOf(ProviderTemporarilyUnavailableError);
});
~~~

Đây là test minh họa. Nếu hợp đồng biểu diễn lỗi bằng union result thay vì exception, hãy assert đúng result đó. Điểm cần giữ là consumer nhận semantics ổn định, không bị phụ thuộc vào mã lỗi hoặc class riêng của SDK.

## 8. Phân biệt lỗi có thể retry và lỗi không nên retry

Retry không phải phản ứng mặc định với mọi lỗi. Test cần bảo đảm chính sách phân loại lỗi đúng.

| Loại lỗi | Retry tự động? | Lý do |
|---|---|---|
| Input validation thất bại | Không | Gửi lại cùng dữ liệu không sửa được lỗi |
| Từ chối nghiệp vụ | Thường không | Cần thay đổi điều kiện hoặc dữ liệu |
| 401/403 | Không retry liên tục | Cần sửa credential hoặc quyền |
| 429 | Có điều kiện | Tôn trọng Retry-After và giới hạn |
| Timeout với kết quả chưa rõ | Chỉ khi an toàn | Provider có thể đã thực hiện tác dụng phụ |
| 5xx | Có điều kiện | Cần idempotency và retry budget |
| DNS/network tạm thời | Có thể | Cần backoff và deadline |
| Response sai schema | Thường không retry ngay | Có thể là incompatibility cần xử lý |

Test retry nên xác nhận:
- Số lần thử tối đa.
- Khoảng chờ/backoff hoặc việc tôn trọng Retry-After.
- Không retry lỗi validation hay từ chối nghiệp vụ.
- Dùng cùng idempotency key cho cùng một thao tác.
- Dừng retry khi vượt deadline hoặc cancellation.
- Lỗi cuối cùng được ánh xạ đúng.
- Không tạo tác dụng phụ trùng khi response đầu tiên bị mất.

Không nên để test chờ thật nhiều giây. Tiêm retry scheduler hoặc fake timer để tiến thời gian có kiểm soát.

## 9. Kiểm thử kết quả chưa xác định sau timeout

Một timeout chỉ nói rằng caller không nhận được kết quả trong thời gian chờ. Nó không chứng minh provider chưa thực hiện thao tác.

Ví dụ, ứng dụng gửi lệnh capture thanh toán. Provider xử lý thành công nhưng response bị mất. Nếu ứng dụng gửi một lệnh mới với idempotency key khác, khách hàng có thể bị thu tiền hai lần.

Hợp đồng nên hỗ trợ tra cứu trạng thái theo định danh ổn định:

~~~ts
interface PaymentGateway {
  capture(command: CaptureCommand): Promise<CaptureResult>;
  findByIdempotencyKey(key: string): Promise<PaymentStatus | null>;
}
~~~

Test quan trọng:
1. Provider ghi nhận capture nhưng fake transport ném timeout trước khi trả response.
2. Adapter biểu diễn kết quả là unknown hoặc lỗi có thể tra cứu.
3. Application không tạo idempotency key mới.
4. Lần kiểm tra trạng thái sau đó tìm thấy giao dịch đã hoàn tất.
5. Use case cập nhật trạng thái mà không gửi capture lần thứ hai.

Test này kiểm tra một hợp đồng cộng tác quan trọng hơn việc chỉ assert rằng timeout đã được ném ra.

## 10. Kiểm thử ranh giới thời gian: trước, đúng và sau mốc

Các lỗi thời gian thường xuất hiện ở điểm biên. Ví dụ reservation hết hạn lúc 12:00:00.000. Hợp đồng phải xác định thời điểm đúng bằng expiresAt còn hiệu lực hay đã hết hạn.

Nếu quy tắc là now < expiresAt, thì:
- Trước hạn: còn hiệu lực.
- Đúng hạn: hết hiệu lực.
- Sau hạn: hết hiệu lực.

Không nên để một thành phần dùng < còn thành phần khác dùng <=. Test cần khóa semantics này.

~~~ts
interface Clock {
  now(): Date;
}

class ReservationPolicy {
  constructor(private readonly clock: Clock) {}

  canConfirm(expiresAt: Date): boolean {
    return this.clock.now().getTime() < expiresAt.getTime();
  }
}
~~~

Fake clock:

~~~ts
class FakeClock implements Clock {
  private current: Date;

  constructor(initial: Date) {
    this.current = new Date(initial.getTime());
  }

  now(): Date {
    return new Date(this.current);
  }

  set(value: Date): void {
    this.current = new Date(value.getTime());
  }

  advanceBy(milliseconds: number): void {
    this.current = new Date(this.current.getTime() + milliseconds);
  }
}
~~~

Kiểm thử ba điểm:

~~~ts
it("treats expiry as an exclusive upper bound", () => {
  const expiry = new Date("2030-05-01T12:00:00.000Z");
  const clock = new FakeClock(new Date("2030-05-01T11:59:59.999Z"));
  const policy = new ReservationPolicy(clock);

  expect(policy.canConfirm(expiry)).toBe(true);

  clock.set(new Date("2030-05-01T12:00:00.000Z"));
  expect(policy.canConfirm(expiry)).toBe(false);

  clock.set(new Date("2030-05-01T12:00:00.001Z"));
  expect(policy.canConfirm(expiry)).toBe(false);
});
~~~

Các mốc thời gian trong test phải cố định và timezone rõ ràng. Không dùng thời gian hiện tại của máy làm dữ liệu test nếu kết quả cần xác định.

## 11. Phân biệt wall clock với monotonic clock

Hai loại đồng hồ phục vụ hai mục đích khác nhau:

- **Wall clock** biểu diễn thời điểm trên lịch, ví dụ 2030-05-01T12:00:00Z. Dùng cho ngày tạo, thời điểm hết hạn và timestamp trao đổi giữa hệ thống.
- **Monotonic clock** đo thời lượng đã trôi qua. Nó không bị lùi khi đồng hồ hệ thống được chỉnh, nên phù hợp cho timeout và elapsed time trong một tiến trình.

Nếu dùng wall clock để đo thời lượng, việc đồng hồ bị chỉnh có thể làm timeout chạy quá sớm hoặc quá muộn. Nếu dùng monotonic clock để lưu thời điểm hết hạn cho hệ thống khác, giá trị đó không có ý nghĩa ổn định ngoài tiến trình.

Có thể tách hai abstraction:

~~~ts
interface WallClock {
  nowEpochMs(): number;
}

interface MonotonicClock {
  elapsedSince(start: number): number;
  timestamp(): number;
}
~~~

Trong test nghiệp vụ về ngày hết hạn, dùng FakeWallClock. Trong test timeout hoặc đo thời lượng, dùng fake monotonic clock hoặc fake scheduler. Đừng dùng cùng một kiểu timestamp cho mọi mục đích nếu semantics khác nhau.

## 12. Kiểm thử timeout mà không chờ thời gian thực

Một test dùng sleep(5000) để xác nhận timeout sẽ chậm và dễ flaky. Hãy tiêm scheduler hoặc fake timer để kiểm soát thời gian.

Ví dụ interface:

~~~ts
interface Scheduler {
  wait(milliseconds: number, signal?: AbortSignal): Promise<void>;
}
~~~

Một fake scheduler có thể ghi nhận thời lượng yêu cầu và cho test chủ động hoàn tất hoặc reject. Với thư viện có fake timers, có thể tiến đồng hồ ảo đến ngay trước và đúng deadline.

Test nên kiểm tra:
- Operation hoàn tất trước deadline thì trả kết quả.
- Operation chưa hoàn tất khi deadline đến thì timeout theo hợp đồng.
- Cancellation được phân biệt với timeout nếu ứng dụng cần hai semantics khác nhau.
- Timer được dọn sau khi operation hoàn tất.
- Một operation đã bị timeout không được tự ý cập nhật trạng thái muộn nếu hợp đồng không cho phép.
- Tài nguyên chỉ được giải phóng khi operation thực sự dừng hoặc đã được cô lập an toàn.

Cần lưu ý: Promise.race() với một timer chỉ làm caller ngừng chờ. Nó không tự hủy tác vụ còn lại. Nếu operation tiếp tục chạy, test phải xác minh cancellation hoặc cơ chế xử lý kết quả đến trễ.

## 13. Kiểm thử timezone, ngày lịch và khoảng thời gian

Ngày giờ thường gây lỗi ở ranh giới khi hệ thống xử lý timezone, daylight saving time hoặc ngày cuối tháng.

Các tình huống nên kiểm tra:
- Timestamp có offset khác nhau nhưng cùng một instant.
- Ngày không tồn tại như 30/02.
- Mốc thời gian có timezone thiếu hoặc sai định dạng.
- Chuyển ngày qua nửa đêm theo timezone nghiệp vụ.
- Ngày cuối tháng, năm nhuận và chuyển năm.
- Khoảng thời gian bắt đầu bằng kết thúc hoặc kết thúc trước bắt đầu.
- DST tạo ra thời điểm local bị bỏ qua hoặc lặp lại ở những timezone có áp dụng.

Không nên so sánh chuỗi ngày theo thứ tự từ điển nếu định dạng không bảo đảm thứ tự thời gian. Parse thành instant hoặc kiểu ngày lịch thích hợp và quy định timezone trong hợp đồng.

Ví dụ:
- 2029-02-29 không phải ngày hợp lệ vì 2029 không phải năm nhuận.
- 2030-05-01T12:00:00+07:00 và 2030-05-01T05:00:00Z biểu diễn cùng một instant.
- “Hạn đến cuối ngày” cần xác định cuối ngày ở timezone nào, không thể mặc định timezone của máy chạy ứng dụng.

Với nghiệp vụ chỉ quan tâm ngày lịch như ngày sinh hoặc ngày nghỉ, hãy dùng kiểu date-only thay vì ép thành timestamp UTC rồi có nguy cơ lệch ngày.

## 14. Kiểm thử dữ liệu sai từ provider

Dữ liệu nhận từ provider cũng là input không đáng tin cậy. Không nên chỉ validate request vào hệ thống rồi tin mọi response bên ngoài.

Các lỗi thường gặp:
- Provider trả thiếu trường bắt buộc.
- Trường số trở thành chuỗi.
- Enum có giá trị mới.
- Timestamp sai định dạng.
- Danh sách có phần tử trùng hoặc vượt kích thước.
- Response rỗng trong khi hợp đồng yêu cầu nội dung.
- Content-Type không khớp payload.
- Provider trả HTML lỗi thay vì JSON.
- Một field có cấu trúc lồng nhau khác với schema dự kiến.

Adapter nên parse và xác thực response trước khi tạo object nội bộ. Nếu response không đáp ứng hợp đồng, trả một lỗi integration/protocol có thể quan sát và không đưa object sai cấu trúc vào domain.

~~~ts
function parseProviderPayment(input: unknown): PaymentOutcome {
  if (typeof input !== "object" || input === null) {
    throw new ProviderProtocolError("Payment response must be an object");
  }

  const record = input as Record<string, unknown>;

  if (record.status === "authorized" && typeof record.id === "string") {
    return { status: "authorized", paymentId: record.id };
  }

  if (record.status === "declined") {
    return {
      status: "declined",
      reason: mapDeclineReason(record.reason)
    };
  }

  throw new ProviderProtocolError("Unsupported payment response");
}
~~~

Test response parser cần dùng payload hợp lệ, thiếu field, sai kiểu và trạng thái không biết. Nếu provider bổ sung enum mới, quyết định là bỏ qua, chuyển thành unknown hay từ chối phải được ghi rõ trong hợp đồng. Không nên cast response sang kiểu nội bộ mà không kiểm tra.

## 15. Kiểm thử message trùng, đến trễ và sai thứ tự

Message broker thường giao lại message. Consumer có thể nhận cùng event nhiều lần hoặc nhận event cũ sau event mới. Các điều kiện này là một phần của hợp đồng cộng tác.

Ví dụ OrderConfirmed có version 4 đến sau OrderCancelled version 5. Consumer không nên ghi đè trạng thái mới bằng event cũ nếu hợp đồng quy định version tăng dần.

Các test nên xác nhận:
- Cùng event ID được xử lý lặp mà không tạo tác dụng phụ trùng.
- Event version cũ bị bỏ qua hoặc xử lý theo chính sách đã định.
- Event không đúng aggregate hoặc tenant bị từ chối.
- Payload không hợp lệ được đưa vào dead-letter/quarantine theo quy trình.
- Handler thất bại tạm thời có retry có giới hạn.
- Lỗi không thể retry không tạo vòng lặp vô hạn.
- Message đến trễ không làm lùi trạng thái nghiệp vụ.

~~~ts
it("does not apply an older event version", async () => {
  const store = new FakeOrderStore({ orderId: "O-1", version: 5 });

  await handler.handle({
    eventId: "E-4",
    orderId: "O-1",
    version: 4,
    type: "order-confirmed"
  });

  expect(store.versionOf("O-1")).toBe(5);
});
~~~

Cách xử lý event cũ phụ thuộc semantics của miền nghiệp vụ. Có hệ thống cần bỏ qua version cũ; có hệ thống cần lưu lịch sử hoặc reconcile. Test phải phản ánh chính sách đó, không mặc định mọi message đến trễ đều có thể bỏ.

## 16. Kết hợp kiểm thử lỗi, thời gian và dữ liệu

Ba nhóm tình huống thường tương tác với nhau. Ví dụ một request chứa timestamp sai được gửi đến provider; provider phản hồi chậm; caller timeout; sau đó response thành công đến muộn. Test riêng từng phần là cần thiết, nhưng cũng nên có một số test tích hợp cho các tương tác quan trọng.

Một ma trận có thể dùng khi review:

| Ranh giới | Lỗi | Thời gian | Dữ liệu |
|---|---|---|---|
| HTTP input | Parse lỗi, validation lỗi | Request deadline | Thiếu field, sai kiểu, vượt giới hạn |
| Provider API | 429, 5xx, timeout, network | Timeout, Retry-After | Response sai schema, enum mới |
| Database | Connection lost, deadlock | Query timeout, lease | Null, constraint, dữ liệu cũ |
| Message broker | Redelivery, handler failure | Message delay, visibility timeout | Payload sai, version không hỗ trợ |
| File import | File unreadable | File quá hạn hoặc job deadline | Encoding sai, cột thiếu, dòng lỗi |
| Module interface | Dependency throw | Clock/deadline contract | Object không thỏa invariant |

Không cần tạo mọi tổ hợp Cartesian giữa tất cả dữ liệu, lỗi và thời gian. Chọn các tổ hợp có thể làm thay đổi quyết định nghiệp vụ hoặc gây tác dụng phụ nguy hiểm. Ví dụ, timeout sau khi gửi payment command cần được kiểm tra cùng idempotency; dữ liệu ngày sai cần được kiểm tra trước khi khởi tạo workflow.

## 17. Kiểm thử property-based và fuzzing cho parser

Test ví dụ cụ thể rất hữu ích, nhưng parser có thể nhận vô số chuỗi và cấu trúc đầu vào. Property-based testing tạo nhiều input để kiểm tra các thuộc tính luôn phải đúng.

Một số thuộc tính:
- Parser không bao giờ ném exception ngoài hợp đồng khi nhận input bất kỳ.
- Nếu parse thành công, các invariant luôn được giữ.
- Số lượng sau parse luôn là số nguyên trong giới hạn.
- Chuẩn hóa cùng một input hợp lệ nhiều lần cho kết quả ổn định.
- Dữ liệu không hợp lệ không tạo side effect.
- Serializer rồi parser round-trip giữ được semantics với dữ liệu hợp lệ.

Ví dụ thuộc tính:

~~~ts
forAll(validQuantities, quantity => {
  const result = parseCreateItem({
    productId: "P-1",
    quantity
  });

  expect(result.ok).toBe(true);

  if (result.ok) {
    expect(Number.isInteger(result.value.quantity)).toBe(true);
    expect(result.value.quantity).toBeGreaterThanOrEqual(1);
    expect(result.value.quantity).toBeLessThanOrEqual(100);
  }
});
~~~

Đoạn mã là pseudo-test; forAll và validQuantities đại diện cho API của thư viện property-based testing. Fuzzing đặc biệt hữu ích cho parser phức tạp, file importer, protocol decoder và ranh giới nhận dữ liệu không kiểm soát. Cần giới hạn kích thước và thời gian để test không tạo tải vô hạn.

## 18. Không để kiểm thử ranh giới tạo coupling mới

Test có thể trở nên mong manh nếu nó phụ thuộc vào chi tiết triển khai của provider hoặc môi trường.

Tránh:
- Gọi mạng thật trong unit test.
- Dùng sleep cố định để chờ timeout hoặc event.
- Assert toàn bộ response của SDK khi consumer chỉ cần vài trường.
- Dùng database production hoặc dữ liệu dùng chung dễ thay đổi.
- Kiểm tra thứ tự lời gọi private không thuộc hợp đồng.
- Dùng mock quá sâu mô phỏng toàn bộ SDK khiến test chỉ lặp lại giả định của chính test.
- Dựa vào timestamp hiện tại hoặc timezone máy chạy.
- Bỏ qua cleanup của fake server, timer, listener và resource.

Nên:
- Fake port tại application boundary.
- Dùng contract test cho request/response và semantics.
- Dùng fake clock/scheduler cho thời gian.
- Dùng fixture nhỏ, rõ và có chủ đích.
- Dùng sandbox hoặc integration environment cho một số kiểm thử thật.
- Dọn resource trong afterEach/finally.
- Giữ test độc lập và có thể chạy lặp.

Mục tiêu là test hợp đồng mà consumer thực sự dùng. Nếu một thay đổi implementation không làm đổi hợp đồng, phần lớn test consumer không nên phải sửa.

## 19. Quy trình thiết kế bộ kiểm thử ranh giới

Khi thêm hoặc thay một ranh giới, hãy làm theo các bước:

1. **Xác định contract:** ghi rõ input, output, lỗi, thời gian, ownership và semantics.
2. **Phân loại input:** parse, cấu trúc, giới hạn và quy tắc nghiệp vụ.
3. **Liệt kê lỗi có thể quan sát:** validation, từ chối, timeout, network, protocol và lỗi không xác định.
4. **Xác định mốc thời gian:** deadline, expiry, timeout, freshness và timezone.
5. **Chọn test double:** fake port, fake clock, fake scheduler, stub server hoặc sandbox.
6. **Viết test thành công và failure path:** không chỉ test một trường hợp lỗi chung.
7. **Kiểm tra side effect:** lỗi có tạo ghi dữ liệu, thanh toán, message hoặc trạng thái một phần không?
8. **Kiểm tra tính lặp:** retry, duplicate message và request lặp có an toàn không?
9. **Kiểm tra dữ liệu trả về:** provider response cũng phải được xác thực.
10. **Đo và quan sát:** log/metric đủ để phân biệt lỗi input, lỗi provider và lỗi nội bộ, không lộ dữ liệu nhạy cảm.

Có thể bắt đầu với một ranh giới có rủi ro cao như payment, identity, file import hoặc message consumer. Khi hợp đồng và test pattern đã rõ, áp dụng cho các ranh giới khác theo nhu cầu.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ test dữ liệu hợp lệ | Lỗi parse và validation lọt vào production | Test thiếu field, sai kiểu và giới hạn |
| Cast input sang type mà không validate | Dữ liệu runtime không tuân theo kiểu compile-time | Parse từ unknown tại boundary |
| Gom mọi lỗi thành 500 | Consumer không biết cần sửa input, retry hay báo lỗi | Phân loại lỗi theo contract |
| Retry mọi lỗi | Tác dụng phụ trùng và tải tăng | Retry có điều kiện, idempotency và deadline |
| Coi timeout là provider thất bại | Có thể gửi lặp thao tác đã thành công | Biểu diễn unknown và tra cứu trạng thái |
| Dùng sleep trong test | Test chậm, flaky | Fake clock, fake scheduler hoặc fake timer |
| Dùng wall clock đo timeout | Đồng hồ hệ thống bị chỉnh làm sai thời lượng | Dùng monotonic clock |
| Chỉ validate request vào | Response provider sai schema lọt vào domain | Validate cả inbound và outbound boundary |
| Bỏ qua message trùng/đến trễ | Tác dụng phụ lặp hoặc trạng thái bị lùi | Idempotency, version và ordering policy |
| Mock quá sâu SDK | Test xác nhận mock chứ không xác nhận contract | Tách unit, contract và integration tests |
| Log nguyên payload lỗi | Rò token, PII hoặc dữ liệu nhạy cảm | Log mã lỗi, correlation và metadata đã lọc |

## 21. Checklist review

Trước khi chấp nhận một bộ kiểm thử ranh giới, hãy hỏi:

- [ ] Hợp đồng input/output và lỗi đã rõ chưa?
- [ ] Parser kiểm tra kiểu runtime, trường bắt buộc, giới hạn và quan hệ giữa trường chưa?
- [ ] Dữ liệu sai được reject hoặc normalize theo quy tắc công bố chưa?
- [ ] Response từ provider cũng được validate chưa?
- [ ] Có test lỗi mạng, timeout, 429, 5xx và response sai schema không?
- [ ] Lỗi có thể retry được phân biệt với lỗi không retry được chưa?
- [ ] Timeout có được phân biệt với cancellation và kết quả chưa xác định không?
- [ ] Test thời gian có kiểm tra trước, đúng và sau deadline/expiry không?
- [ ] Fake clock hoặc fake scheduler có thay thế sleep thật không?
- [ ] Timezone, ngày lịch và wall/monotonic clock có đúng semantics không?
- [ ] Có kiểm tra request lặp, message trùng và message đến trễ không?
- [ ] Test có xác nhận side effect và trạng thái sau lỗi không?
- [ ] Fake, timer, listener và resource được cleanup sau test không?
- [ ] Log/test fixture có tránh lộ secret và dữ liệu nhạy cảm không?

## Kết luận

Kiểm thử lỗi, thời gian và dữ liệu không hợp lệ tại ranh giới giúp xác nhận các thành phần cộng tác an toàn khi thế giới bên ngoài không đáp ứng giả định lý tưởng. Hãy parse và validate dữ liệu runtime ở điểm vào, kiểm tra cả response của provider, phân loại lỗi theo khả năng retry và biểu diễn kết quả chưa xác định khi timeout. Dùng fake clock và scheduler để kiểm thử trước, đúng và sau deadline mà không phụ thuộc thời gian thực. Kiểm tra message trùng, đến trễ và side effect để bảo vệ trạng thái nghiệp vụ. Khi test dựa trên hợp đồng công khai, một thành phần có thể thay implementation hoặc provider mà consumer vẫn được bảo vệ bởi cùng bộ kiểm thử ranh giới.
