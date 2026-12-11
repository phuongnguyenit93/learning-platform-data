# Xác định tiền điều kiện, hậu điều kiện và bất biến

Hai thành phần chỉ có thể cộng tác ổn định khi chúng hiểu rõ trách nhiệm và cam kết của nhau. Một API có tên phương thức và kiểu tham số vẫn có thể gây hiểu nhầm nếu không nói rõ caller phải cung cấp điều kiện gì, callee bảo đảm điều gì sau khi thực hiện và trạng thái nào luôn phải được giữ đúng.

**Design by Contract (thiết kế theo hợp đồng)** làm rõ các cam kết đó bằng ba khái niệm: tiền điều kiện (*preconditions*), hậu điều kiện (*postconditions*) và bất biến (*invariants*). Tiền điều kiện mô tả điều bên gọi phải bảo đảm trước thao tác. Hậu điều kiện mô tả điều bên cung cấp phải bảo đảm khi thao tác hoàn tất thành công. Bất biến mô tả các quy tắc về trạng thái phải đúng tại những ranh giới công khai của đối tượng hoặc module.

Trong thiết kế liên kết lỏng, hợp đồng rõ ràng giúp caller sử dụng thành phần mà không cần biết cách triển khai. Thành phần có thể thay thuật toán, cấu trúc dữ liệu hoặc công nghệ lưu trữ miễn là vẫn đáp ứng cam kết. Sau bài học này, bạn có thể:

- Phân biệt tiền điều kiện, hậu điều kiện và bất biến.
- Viết hợp đồng cho một API bằng ngôn ngữ nghiệp vụ và biểu thức có thể kiểm tra.
- Xác định trách nhiệm của caller và callee khi điều kiện không được đáp ứng.
- Nhận diện hợp đồng quá mơ hồ hoặc để lộ chi tiết triển khai.
- Dùng kiểm thử để xác minh hợp đồng và bảo vệ ranh giới cộng tác.

## 1. Hợp đồng giữa bên gọi và bên cung cấp

Hãy hình dung một dịch vụ tài khoản cung cấp thao tác rút tiền. Caller muốn rút một khoản khỏi tài khoản; dịch vụ phải xác định yêu cầu hợp lệ và cập nhật số dư. Nếu API chỉ công bố `withdraw(amount)`, hai bên vẫn có thể hiểu khác nhau:

- Caller có phải bảo đảm số tiền lớn hơn 0 không?
- Có được rút bằng loại tiền khác với loại tiền của tài khoản không?
- Tài khoản có thể âm số dư không?
- Nếu rút tiền thành công, số dư thay đổi chính xác thế nào?
- Nếu yêu cầu không hợp lệ, trạng thái tài khoản có bị thay đổi một phần không?

Hợp đồng trả lời các câu hỏi này. Nó xác định điều caller phải làm và điều callee cam kết thực hiện. Khi hai bên cùng hiểu hợp đồng, caller không cần biết dịch vụ kiểm tra số dư bằng cách nào hoặc lưu số dư trong bộ nhớ hay cơ sở dữ liệu.

```mermaid
flowchart LR
    Caller[Caller / bên gọi]
    Contract[Hợp đồng API]
    Callee[Callee / bên cung cấp]
    Caller -->|đáp ứng tiền điều kiện| Contract
    Contract -->|quy định kết quả và bất biến| Callee
    Callee -->|đáp ứng hậu điều kiện| Caller
```

Ba khái niệm thường được mô tả ngắn gọn như sau:

| Thành phần hợp đồng | Câu hỏi | Trách nhiệm chính |
|---|---|---|
| Tiền điều kiện | Điều gì phải đúng trước khi gọi? | Caller bảo đảm đầu vào và trạng thái ban đầu hợp lệ |
| Hậu điều kiện | Điều gì phải đúng sau khi thao tác thành công? | Callee bảo đảm kết quả và tác động đã cam kết |
| Bất biến | Quy tắc nào luôn phải đúng tại ranh giới công khai? | Thành phần sở hữu trạng thái bảo vệ quy tắc đó |

## 2. Tiền điều kiện: caller phải bảo đảm điều gì?

**Tiền điều kiện** là điều kiện phải đúng trước khi một thao tác bắt đầu. Nó xác định miền đầu vào hoặc trạng thái mà callee chấp nhận để có thể thực hiện cam kết.

Với thao tác `withdraw(amount)`, các tiền điều kiện có thể là:

- `amount` không phải `null`.
- Số tiền lớn hơn 0.
- Loại tiền của khoản rút giống loại tiền của tài khoản.
- Tài khoản đang hoạt động và cho phép giao dịch.
- Số dư hiện tại đủ để đáp ứng khoản rút.

Tiền điều kiện cần cụ thể và có thể kiểm tra. Câu “số tiền hợp lệ” là chưa đủ nếu không định nghĩa hợp lệ nghĩa là gì.

### Ví dụ trong Java

```java
void withdraw(Money amount) {
    Objects.requireNonNull(amount, "amount");
    if (amount.isZeroOrNegative()) {
        throw new InvalidAmountException();
    }
    if (!balance.currency().equals(amount.currency())) {
        throw new CurrencyMismatchException();
    }
    if (balance.isLessThan(amount)) {
        throw new InsufficientFundsException();
    }

    balance = balance.subtract(amount);
}
```

Đoạn mã kiểm tra các điều kiện trước khi cập nhật số dư. Trong tài liệu API, cần mô tả các điều kiện này để caller có thể chuẩn bị yêu cầu đúng và xử lý lỗi dự kiến.

Không nên đặt mọi quy tắc vào tiền điều kiện của caller. Nếu caller không thể biết hoặc bảo đảm một điều kiện, chẳng hạn số dư có thể thay đổi do giao dịch đồng thời, callee phải kiểm tra điều kiện đó một cách an toàn tại nơi sở hữu trạng thái. Hợp đồng có thể yêu cầu “số dư đủ tại thời điểm giao dịch được xử lý”, còn implementation phải dùng cơ chế khóa, transaction hoặc cập nhật có điều kiện để bảo đảm.

## 3. Hậu điều kiện: callee cam kết điều gì?

**Hậu điều kiện** là điều phải đúng sau khi thao tác hoàn tất thành công, với giả định tiền điều kiện đã được đáp ứng. Hậu điều kiện mô tả kết quả quan sát được mà caller có quyền dựa vào.

Với `withdraw(amount)`, hậu điều kiện có thể là:

- Số dư mới bằng số dư trước thao tác trừ đi `amount`.
- Loại tiền của số dư không thay đổi.
- Một giao dịch rút tiền được ghi nhận với đúng số tiền và tài khoản.
- Không có khoản tiền nào khác bị trừ.

Ta có thể biểu diễn một phần hậu điều kiện bằng công thức:

\[
balance_{after} = balance_{before} - amount
\]

Đây là cam kết về hành vi. Caller không cần biết implementation dùng câu lệnh SQL, cập nhật object trong bộ nhớ hay gửi lệnh tới một hệ thống tài khoản khác. Bất kỳ implementation nào được dùng thay thế cũng phải đáp ứng cùng hậu điều kiện.

Hậu điều kiện cũng cần mô tả rõ kết quả khi thao tác thất bại. Ví dụ, nếu số dư không đủ, API có thể cam kết ném `InsufficientFundsException` và không thay đổi số dư. Cam kết “không thay đổi trạng thái khi thất bại” rất hữu ích vì caller có thể xử lý lỗi mà không phải đoán thao tác đã thực hiện một phần hay chưa.

## 4. Bất biến: quy tắc trạng thái luôn phải được giữ

**Bất biến** là điều kiện về trạng thái phải đúng trước và sau mỗi thao tác công khai của một đối tượng hoặc module. Trong lúc một phương thức đang thực hiện, implementation có thể tạm thời đi qua trạng thái trung gian; điều quan trọng là bất biến được khôi phục trước khi điều khiển trở lại caller và không bị phá vỡ ở ranh giới công khai.

Với đối tượng tài khoản, các bất biến có thể là:

- Số dư không âm.
- Số dư luôn có một loại tiền xác định.
- Mã tài khoản không rỗng và không thay đổi sau khi tạo.
- Mọi giao dịch được ghi nhận đều thuộc về tài khoản đó.

Ví dụ, nếu `balance` là một trường private nhưng có một setter công khai cho phép đặt số dư âm, việc đóng gói dữ liệu chưa bảo vệ được bất biến. Cần kiểm soát mọi thao tác có thể làm thay đổi trạng thái.

```java
final class Account {
    private final AccountId id;
    private Money balance;

    Account(AccountId id, Money openingBalance) {
        this.id = Objects.requireNonNull(id);
        this.balance = Objects.requireNonNull(openingBalance);
        if (openingBalance.isNegative()) {
            throw new IllegalArgumentException("Số dư ban đầu không được âm");
        }
    }

    void deposit(Money amount) {
        requirePositive(amount);
        requireSameCurrency(amount);
        balance = balance.add(amount);
    }

    void withdraw(Money amount) {
        requirePositive(amount);
        requireSameCurrency(amount);
        if (balance.isLessThan(amount)) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }

    Money balance() {
        return balance;
    }
}
```

Trong ví dụ, constructor và các thao tác công khai giữ số dư không âm. Không có setter tùy ý cho caller. Đây là cách bảo vệ bất biến thông qua encapsulation và các phương thức có ý nghĩa nghiệp vụ.

## 5. Nhìn ba khái niệm trong cùng một hợp đồng

Với thao tác rút tiền của tài khoản, hợp đồng có thể được viết thành bảng:

| Loại | Cam kết |
|---|---|
| Tiền điều kiện | Tài khoản đang hoạt động; `amount` khác null, lớn hơn 0, cùng loại tiền và số dư đủ tại thời điểm xử lý |
| Hậu điều kiện khi thành công | Số dư giảm đúng `amount`; giao dịch rút tiền được ghi nhận; loại tiền không đổi |
| Hậu điều kiện khi thất bại | Lỗi được biểu diễn bằng loại lỗi đã công bố; số dư và lịch sử giao dịch không bị cập nhật một phần |
| Bất biến | Số dư không âm; mã tài khoản không đổi; mọi giao dịch thuộc đúng tài khoản |

Một cách diễn đạt hình thức thường dùng là **Hoare triple**:

\[
\{P\}\; operation \;\{Q\}
\]

Trong đó:

- (P) là tiền điều kiện (*precondition*).
- `operation` là thao tác được thực hiện.
- (Q) là hậu điều kiện (*postcondition*).

Ví dụ:

\[
\{amount > 0 \land balance \ge amount\}
\ withdraw(amount)\
\{balance' = balance - amount\}
\]

Ký hiệu (balance') là số dư sau thao tác. Bất biến (balance \ge 0) phải tiếp tục đúng sau khi thao tác hoàn tất.

## 6. Phân chia trách nhiệm giữa caller và callee

Hợp đồng hữu ích khi nó xác định rõ ai chịu trách nhiệm cho từng điều kiện. Nếu phân chia sai, caller và callee có thể cùng giả định bên kia đã kiểm tra.

| Tình huống | Caller nên làm | Callee phải làm |
|---|---|---|
| Đầu vào có định dạng rõ ràng | Gửi đúng định dạng theo hợp đồng | Xác thực điều kiện cần thiết và trả lỗi đã công bố khi không hợp lệ |
| Điều kiện phụ thuộc trạng thái hiện tại | Có thể kiểm tra trước để cải thiện trải nghiệm | Kiểm tra lại một cách an toàn tại nơi sở hữu trạng thái |
| Kết quả thao tác | Dùng kết quả theo ngữ nghĩa đã công bố | Trả kết quả đáp ứng hậu điều kiện |
| Trạng thái nội bộ | Không sửa trực tiếp trạng thái của callee | Bảo vệ bất biến qua các thao tác công khai |
| Lỗi | Xử lý các lỗi đã được công bố | Không để trạng thái ở tình trạng không được hợp đồng cho phép |

Ví dụ, giao diện có thể kiểm tra sơ bộ số dư trước khi người dùng nhấn xác nhận, nhưng kiểm tra đó không đủ để bảo đảm giao dịch. Một giao dịch khác có thể rút tiền trước khi yêu cầu hiện tại được xử lý. Dịch vụ tài khoản vẫn phải xác minh số dư tại thời điểm cập nhật để tránh hai giao dịch cùng sử dụng một khoản tiền.

## 7. Hợp đồng giúp giảm phụ thuộc vào implementation như thế nào?

Giả sử ứng dụng có hai implementation của `AccountRepository`:

- `InMemoryAccountRepository` lưu tài khoản trong một map.
- `SqlAccountRepository` lưu tài khoản trong cơ sở dữ liệu quan hệ.

Caller chỉ cần hợp đồng:

```java
interface AccountRepository {
    Optional<Account> findById(AccountId id);
    void save(Account account);
}
```

Hợp đồng cần làm rõ các cam kết như:

- `findById` trả về `Optional.empty()` khi không tìm thấy tài khoản.
- `save` lưu trạng thái tài khoản theo đúng mã định danh.
- Nếu lưu thất bại, lỗi được công bố và caller không được hiểu nhầm rằng dữ liệu đã được lưu thành công.
- Cách xử lý cập nhật đồng thời phải phù hợp với yêu cầu nhất quán đã cam kết.

Caller không cần biết implementation dùng map hay SQL. Tuy nhiên, nếu `save` ở implementation trong bộ nhớ ghi ngay còn implementation SQL chỉ ghi vào cache chưa commit, hai implementation có thể không đáp ứng cùng một hậu điều kiện. Cùng chữ ký interface chưa đủ để chứng minh chúng có thể thay thế nhau; chúng phải cùng tuân thủ ngữ nghĩa hợp đồng.

```mermaid
flowchart LR
    Service[AccountService] --> Contract[AccountRepository]
    Memory[InMemoryAccountRepository] -. triển khai .-> Contract
    SQL[SqlAccountRepository] -. triển khai .-> Contract
```

Dependency injection chọn implementation tại điểm lắp ghép. Hợp đồng xác định hành vi cần giữ; implementation quyết định cách đạt được hành vi đó.

## 8. Hợp đồng và nguyên lý thay thế Liskov

Nguyên lý thay thế Liskov (Liskov Substitution Principle, LSP) liên quan trực tiếp đến hợp đồng: một implementation hoặc kiểu con phải có thể được dùng ở nơi mong đợi kiểu cơ sở mà không phá vỡ cam kết của bên sử dụng.

Khi thay implementation:

- Không nên tăng thêm tiền điều kiện mà caller trước đây không cần đáp ứng.
- Không nên làm yếu đi hậu điều kiện mà caller có quyền dựa vào.
- Không được phá vỡ bất biến của abstraction hoặc kiểu cơ sở.
- Các lỗi và tác dụng phụ quan trọng phải tiếp tục phù hợp với hợp đồng.

Ví dụ, nếu `AccountRepository.save` cam kết lưu trạng thái trước khi trả về thành công, implementation mới không thể chỉ đưa dữ liệu vào một hàng đợi chưa được bảo đảm bền vững rồi trả về như thể đã lưu xong. Nếu implementation mới cần thêm một điều kiện như caller phải cung cấp transaction riêng, đó có thể là thay đổi tiền điều kiện và làm các caller hiện tại không còn sử dụng thay thế được.

LSP không yêu cầu mọi implementation có cách làm giống nhau. Chúng có thể dùng thuật toán, cấu trúc lưu trữ và cơ chế đồng bộ khác nhau, miễn là hành vi quan sát được vẫn thỏa hợp đồng.

## 9. Cách viết hợp đồng rõ ràng cho API

Khi thiết kế một phương thức hoặc endpoint, hãy mô tả tối thiểu các phần sau:

1. **Mục đích:** thao tác phục vụ nhu cầu nghiệp vụ nào?
2. **Tiền điều kiện:** đầu vào, trạng thái và quyền nào phải hợp lệ trước khi xử lý?
3. **Hậu điều kiện thành công:** dữ liệu hoặc trạng thái nào được bảo đảm sau khi hoàn tất?
4. **Lỗi:** những điều kiện thất bại nào có thể xảy ra và được biểu diễn ra sao?
5. **Bất biến:** quy tắc nào luôn đúng ở ranh giới công khai?
6. **Tính nguyên tử và nhất quán:** thao tác có thể cập nhật một phần không; điều gì xảy ra khi lỗi giữa chừng?
7. **Tác dụng phụ:** có gửi sự kiện, tạo bản ghi audit hoặc kích hoạt tác vụ khác không?

Ví dụ mô tả API:

| Thuộc tính | `POST /accounts/{id}/withdrawals` |
|---|---|
| Mục đích | Rút tiền khỏi tài khoản |
| Tiền điều kiện | Người gọi được phép giao dịch trên tài khoản; số tiền dương; loại tiền được hỗ trợ |
| Hậu điều kiện thành công | Số dư giảm đúng số tiền; giao dịch rút tiền được ghi nhận; trả mã giao dịch |
| Lỗi nghiệp vụ | Tài khoản không tồn tại, bị khóa, không đủ số dư hoặc loại tiền không hợp lệ |
| Bất biến | Số dư không âm; giao dịch gắn với đúng tài khoản |
| Tác dụng phụ | Ghi lịch sử giao dịch và phát sự kiện theo cam kết của API |

Với API phân tán, cần làm rõ thêm tính idempotent nếu caller có thể gửi lại request sau timeout. Nếu cùng một yêu cầu được gửi hai lần, hợp đồng cần xác định liệu có tạo hai giao dịch hay trả lại kết quả của giao dịch đầu tiên.

## 10. Hợp đồng mơ hồ hoặc quá chặt đều gây coupling

Hợp đồng quá mơ hồ khiến caller phải đoán cách sử dụng. Hợp đồng quá chặt lại buộc caller biết chi tiết triển khai.

| Hợp đồng chưa tốt | Vấn đề | Cách diễn đạt tốt hơn |
|---|---|---|
| “Truyền dữ liệu hợp lệ” | Không định nghĩa hợp lệ | Nêu trường bắt buộc, miền giá trị và lỗi tương ứng |
| “Trả về kết quả” | Không nói rõ kết quả biểu thị điều gì | Định nghĩa trạng thái và ý nghĩa của từng giá trị |
| “Lưu dữ liệu vào bảng `accounts_v2`” | Để lộ cấu trúc lưu trữ | Cam kết dữ liệu tài khoản được lưu bền vững theo điều kiện đã nêu |
| “Caller phải gọi `validate()`, sau đó `prepareMap()` rồi mới `commitRow()`” | Bắt caller điều phối thuật toán nội bộ | Cung cấp thao tác có ý nghĩa như `save(account)` hoặc `withdraw(amount)` |
| “Không bao giờ phát sinh lỗi” | Cam kết không thực tế và không thể kiểm chứng | Liệt kê lỗi nghiệp vụ và lỗi hạ tầng có thể xảy ra |

Một API tốt công bố đủ điều caller cần để sử dụng và xử lý kết quả. Nó giữ kín thứ tự các bước nội bộ, tên bảng, thuật toán, thư viện và cấu trúc dữ liệu trừ khi đó là một phần có chủ đích của hợp đồng.

## 11. Kiểm thử tiền điều kiện, hậu điều kiện và bất biến

Kiểm thử hợp đồng nên bao phủ cả trường hợp hợp lệ và không hợp lệ. Mỗi nhóm kiểm thử trả lời một câu hỏi khác nhau:

| Nhóm kiểm thử | Câu hỏi | Ví dụ |
|---|---|---|
| Tiền điều kiện | Đầu vào không hợp lệ có bị từ chối đúng cách không? | Rút số tiền bằng 0 hoặc sai loại tiền |
| Hậu điều kiện | Khi thành công, kết quả có đúng cam kết không? | Số dư giảm đúng số tiền và giao dịch được ghi nhận |
| Bất biến | Trạng thái có tiếp tục hợp lệ sau mọi thao tác công khai không? | Số dư không âm sau nạp và rút |
| Trường hợp lỗi | Khi thất bại, có tránh cập nhật một phần không? | Rút quá số dư không làm thay đổi số dư |
| Contract test | Các implementation có cùng tuân thủ hợp đồng không? | Chạy cùng bộ test trên repository trong bộ nhớ và repository SQL |

Ví dụ kiểm thử bằng JUnit có thể mô tả hành vi:

```java
@Test
void withdrawReducesBalanceByRequestedAmount() {
    Account account = accountWithBalance("100.00", "VND");

    account.withdraw(money("30.00", "VND"));

    assertEquals(money("70.00", "VND"), account.balance());
}

@Test
void withdrawMoreThanBalanceLeavesAccountUnchanged() {
    Account account = accountWithBalance("100.00", "VND");

    assertThrows(
        InsufficientFundsException.class,
        () -> account.withdraw(money("120.00", "VND"))
    );

    assertEquals(money("100.00", "VND"), account.balance());
}
```

Hai kiểm thử xác minh hậu điều kiện thành công và cam kết trạng thái không đổi khi vi phạm tiền điều kiện. Cần bổ sung kiểm thử cho số tiền âm, loại tiền khác và các bất biến liên quan.

Với một interface có nhiều implementation, hãy tạo bộ contract test dùng chung. Bộ test nên xác minh ngữ nghĩa, không yêu cầu implementation phải có cùng cấu trúc dữ liệu hoặc câu lệnh truy vấn.

## 12. Quy trình xác định hợp đồng trước khi triển khai

Khi thêm hoặc sửa một API, có thể thực hiện theo trình tự:

1. **Xác định caller và callee.** Ai gọi, ai sở hữu dữ liệu và ai chịu trách nhiệm cho thao tác?
2. **Viết tiền điều kiện.** Caller phải cung cấp dữ liệu, quyền và trạng thái nào?
3. **Viết hậu điều kiện.** Khi thành công, điều gì được bảo đảm về kết quả và tác động?
4. **Xác định bất biến.** Những quy tắc nào phải đúng trước và sau thao tác công khai?
5. **Mô tả lỗi và tác dụng phụ.** Điều gì xảy ra khi tiền điều kiện không thỏa hoặc implementation gặp lỗi?
6. **Kiểm tra mức độ trừu tượng.** Hợp đồng có vô tình để lộ thuật toán, bảng dữ liệu, thư viện hoặc thứ tự xử lý nội bộ không?
7. **Viết kiểm thử hợp đồng.** Kiểm tra các điều kiện, kết quả và trạng thái lỗi có thể quan sát.
8. **Thử thay implementation.** Xác minh caller vẫn hoạt động khi thay cách lưu trữ hoặc thuật toán mà hợp đồng không đổi.

Nếu không thể viết rõ hậu điều kiện hoặc bất biến, có thể trách nhiệm của module chưa được xác định tốt. Hãy xem lại quyền sở hữu trạng thái và chia thao tác thành những hợp đồng có ý nghĩa hơn.

## Ghi nhớ

Tiền điều kiện xác định điều caller phải bảo đảm trước thao tác; hậu điều kiện xác định điều callee cam kết sau khi thành công; bất biến bảo vệ các quy tắc trạng thái tại ranh giới công khai. Ba khái niệm tạo thành hợp đồng giúp các thành phần cộng tác mà không cần biết thuật toán hoặc cấu trúc lưu trữ của nhau. Hợp đồng phải rõ về đầu vào, kết quả, lỗi và tác dụng phụ, đồng thời đủ độc lập với implementation để có thể thay thế an toàn. Kiểm thử hợp đồng xác minh các cam kết đó và giúp duy trì loose coupling khi hệ thống thay đổi.
