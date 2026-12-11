# Giữ quy tắc và dữ liệu bảo vệ cùng một bất biến ở vị trí phù hợp

Một thành phần có tính gắn kết tốt khi dữ liệu và những hành vi chịu trách nhiệm duy trì dữ liệu đó được tổ chức cùng nhau theo một mục đích rõ ràng. Nếu trạng thái nằm ở một nơi nhưng quy tắc bảo vệ trạng thái lại rải rác trong controller, service và các module khác, hệ thống dễ xuất hiện những đường cập nhật bỏ qua kiểm tra. Một thay đổi nhỏ cũng có thể khiến các nơi sử dụng dữ liệu phải sửa đồng thời.

Thiết kế liên kết lỏng cần xác định đúng nơi sở hữu dữ liệu và **bất biến** (*invariant*) của nó. Bất biến là điều kiện phải luôn đúng đối với trạng thái hợp lệ của hệ thống. Khi dữ liệu và quy tắc bảo vệ bất biến được đặt tại ranh giới sở hữu phù hợp, thành phần có thể tự bảo vệ trạng thái của mình và các bên khác cộng tác qua hợp đồng rõ ràng.

Sau bài học, người học có thể xác định bất biến, chọn nơi đặt dữ liệu và quy tắc tương ứng, phân biệt trách nhiệm của đối tượng nghiệp vụ với service điều phối, và kiểm thử ranh giới để bảo đảm mọi đường cập nhật đều duy trì trạng thái hợp lệ.

## 1. Bất biến và quyền sở hữu dữ liệu

Bất biến mô tả điều kiện mà trạng thái của một đối tượng hoặc một nhóm đối tượng phải thỏa mãn trong suốt vòng đời hợp lệ. Ví dụ:

- Số dư tài khoản không được âm.
- Số lượng hàng có thể bán không được nhỏ hơn không.
- Một đơn hàng đã giao không thể quay lại trạng thái chờ thanh toán.
- Tổng số tiền phân bổ cho các dòng hóa đơn phải khớp với tổng hóa đơn theo quy tắc làm tròn đã công bố.
- Mỗi mã định danh bên ngoài chỉ được gắn với một hồ sơ trong phạm vi quy định.

Muốn bảo vệ một bất biến, trước hết cần trả lời ba câu hỏi:

1. **Dữ liệu nào tạo nên trạng thái cần bảo vệ?** Xác định các trường, đối tượng hoặc bản ghi liên quan.
2. **Quy tắc nào quyết định một thay đổi có hợp lệ không?** Xác định điều kiện trước và sau khi cập nhật.
3. **Thành phần nào chịu trách nhiệm bảo đảm điều kiện đó luôn đúng?** Thành phần này cần kiểm soát các thao tác làm thay đổi trạng thái.

Ví dụ, nếu `Account` sở hữu số dư, mọi thao tác thay đổi số dư cần đi qua hành vi của `Account`. Một module khác không nên tự đọc số dư rồi ghi giá trị mới vào một trường công khai, vì nó có thể bỏ qua quy tắc rút tiền, giới hạn hoặc ghi nhận lịch sử.

## 2. Khi dữ liệu và quy tắc bị tách rời

Xét một ứng dụng ngân hàng có lớp `Account` chỉ chứa dữ liệu, trong khi `TransferService` tự kiểm tra và cập nhật số dư:

```java
import java.math.BigDecimal;

class Account {
    public BigDecimal balance;

    Account(BigDecimal balance) {
        this.balance = balance;
    }
}

class TransferService {
    void withdraw(Account account, BigDecimal amount) {
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
        if (account.balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Không đủ số dư");
        }

        account.balance = account.balance.subtract(amount);
    }
}
```

Thoạt nhìn, quy tắc rút tiền đã được kiểm tra. Nhưng vì `balance` là dữ liệu công khai, bất kỳ lớp nào cũng có thể thay đổi nó mà không gọi `withdraw`:

```java
account.balance = new BigDecimal("-500");
```

Một controller, batch job hoặc tiến trình hoàn tiền có thể vô tình bỏ qua điều kiện số dư không âm. Nếu mỗi nơi tự viết lại quy tắc, các phiên bản kiểm tra có thể khác nhau. Khi chính sách thay đổi, nhóm phải tìm và sửa mọi nơi đang thực hiện cập nhật.

Vấn đề nằm ở ranh giới sở hữu: `Account` giữ dữ liệu nhưng không kiểm soát cách dữ liệu được thay đổi. Quy tắc bảo vệ trạng thái nằm ở một thành phần khác, nên không có một nơi đáng tin cậy để bảo đảm bất biến.

## 3. Đặt dữ liệu và hành vi cùng nơi sở hữu bất biến

Một cách tổ chức tốt hơn là đóng gói số dư và cung cấp các hành vi có ý nghĩa nghiệp vụ:

```java
import java.math.BigDecimal;

class Account {
    private BigDecimal balance;

    Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Số dư ban đầu không hợp lệ");
        }
        this.balance = openingBalance;
    }

    BigDecimal balance() {
        return balance;
    }

    void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(BigDecimal amount) {
        requirePositive(amount);
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Không đủ số dư");
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
    }
}
```

`balance` được giữ riêng bên trong `Account`. Lớp này kiểm tra số dư ban đầu, từ chối số tiền không hợp lệ và chỉ thay đổi số dư qua `deposit` hoặc `withdraw`. Các bên sử dụng có thể yêu cầu một hành vi nghiệp vụ mà không cần biết cách trạng thái được lưu.

Thiết kế này có ba lợi ích:

- **Bảo vệ bất biến tập trung:** mọi đường cập nhật thông thường đều đi qua các phương thức có trách nhiệm kiểm tra.
- **Gắn kết cao hơn:** dữ liệu và hành vi cùng phục vụ một khái niệm nghiệp vụ là tài khoản.
- **Giảm phụ thuộc vào triển khai:** consumer không cần biết `Account` dùng trường nào hoặc cập nhật số dư bằng cách nào.

Đóng gói ở đây là một cơ chế bảo vệ ranh giới. Chỉ đổi trường `public` thành `private` mà vẫn cung cấp setter tùy ý như `setBalance(...)` thì chưa bảo vệ được bất biến; setter đó vẫn cho phép bên ngoài đưa đối tượng vào trạng thái không hợp lệ.

## 4. Chọn đúng vị trí cho quy tắc

Không phải mọi quy tắc đều cần đặt trong một entity. Vị trí phù hợp phụ thuộc vào dữ liệu được bảo vệ, phạm vi của bất biến và trách nhiệm nghiệp vụ.

| Loại quy tắc | Vị trí thường phù hợp | Ví dụ |
|---|---|---|
| Bất biến của một đối tượng | Chính đối tượng sở hữu trạng thái | `Account.withdraw` bảo đảm số dư không âm |
| Bất biến của một nhóm đối tượng có cùng vòng đời | Aggregate root hoặc thành phần quản lý nhóm đó | `Order` kiểm soát việc thêm dòng hàng và chuyển trạng thái đơn |
| Quy tắc điều phối một use case | Application service | Nạp tài khoản, kiểm tra yêu cầu và gọi các hành vi cần thiết |
| Chính sách nghiệp vụ dùng nhiều dữ liệu hoặc cần thuật toán riêng | Domain service hoặc policy chuyên biệt | Tính phí bảo hiểm dựa trên nhiều yếu tố |
| Ràng buộc toàn vẹn ở mức lưu trữ | Cơ sở dữ liệu, kết hợp với kiểm tra nghiệp vụ | `NOT NULL`, `UNIQUE`, `CHECK` |

Điều quan trọng là quy tắc phải được thực thi tại ranh giới có thể bảo đảm nó. Một kiểm tra ở controller chỉ bảo vệ những yêu cầu đi qua controller đó. Một bất biến của `Account` cần được giữ ngay cả khi thay đổi đến từ API, batch job, message consumer hoặc kiểm thử.

### 4.1. Bất biến của một đối tượng

Nếu điều kiện chỉ liên quan đến trạng thái của một đối tượng, hãy để đối tượng đó sở hữu dữ liệu và hành vi thay đổi nó. Ví dụ, `Account` có thể kiểm tra số tiền rút không vượt số dư.

### 4.2. Bất biến của một nhóm đối tượng

Nếu một điều kiện liên quan đến nhiều đối tượng có cùng vòng đời và cần được thay đổi nhất quán, hãy xác định ranh giới quản lý nhóm. Trong mô hình domain-driven design, aggregate root là điểm vào để thay đổi trạng thái của aggregate. Các đối tượng bên ngoài yêu cầu aggregate root thực hiện thao tác, thay vì sửa trực tiếp thành viên bên trong.

Ví dụ, `Order` có thể quản lý danh sách dòng hàng và bảo đảm đơn đã xác nhận không được thêm dòng mới. Nếu `OrderLine` được truy cập và thay đổi trực tiếp từ nhiều nơi, quy tắc của toàn đơn hàng sẽ khó được bảo vệ.

### 4.3. Quy tắc điều phối hoặc chính sách nhiều thành phần

Một application service phù hợp để điều phối nhiều đối tượng và hạ tầng cho một use case. Nó có thể tải tài khoản, bắt đầu transaction, gọi `withdraw` và `deposit`, rồi lưu kết quả. Nó không nên tự sửa các trường nội bộ hoặc sao chép quy tắc của từng đối tượng.

Một domain service hoặc policy có thể chứa quy tắc nghiệp vụ thực sự liên quan đến nhiều đối tượng mà không thuộc tự nhiên về một đối tượng đơn lẻ. Hãy truyền vào dữ liệu cần thiết và giữ cho hợp đồng của policy rõ ràng.

## 5. Ví dụ: chuyển tiền qua ranh giới điều phối

Chuyển tiền liên quan đến hai tài khoản. Mỗi `Account` chịu trách nhiệm bảo vệ bất biến số dư của chính nó. Use case chuyển tiền chịu trách nhiệm bảo đảm cả thao tác ghi nợ và ghi có cùng thành công hoặc cùng bị hủy.

```java
import java.math.BigDecimal;

interface AccountRepository {
    Account getById(String accountId);
    void save(Account account);
}

interface TransactionRunner {
    void run(Runnable work);
}

class TransferService {
    private final AccountRepository accounts;
    private final TransactionRunner transactions;

    TransferService(
        AccountRepository accounts,
        TransactionRunner transactions
    ) {
        this.accounts = accounts;
        this.transactions = transactions;
    }

    void transfer(String fromId, String toId, BigDecimal amount) {
        if (fromId.equals(toId)) {
            throw new IllegalArgumentException("Tài khoản phải khác nhau");
        }

        transactions.run(() -> {
            Account from = accounts.getById(fromId);
            Account to = accounts.getById(toId);

            from.withdraw(amount);
            to.deposit(amount);

            accounts.save(from);
            accounts.save(to);
        });
    }
}
```

Trong ví dụ, `TransferService` điều phối use case và xác định ranh giới transaction. `Account` vẫn là nơi duy nhất quyết định một lần ghi nợ hoặc ghi có có hợp lệ hay không. Nếu `withdraw` thất bại, transaction cần rollback để không có thay đổi dở dang. Nếu lưu hai tài khoản thành công không thể được bảo đảm trong cùng transaction, hệ thống cần một thiết kế nhất quán khác, chẳng hạn quy trình saga với trạng thái và bù trừ được mô tả rõ.

Ví dụ giả định hai tài khoản nằm trong cùng một transaction store. Nếu chúng thuộc hai dịch vụ hoặc hai cơ sở dữ liệu độc lập, không thể giả định một transaction cục bộ sẽ bảo đảm tính nguyên tử xuyên dịch vụ. Ranh giới bất biến phải được xem xét lại theo khả năng nhất quán thực tế của hệ thống.

## 6. Cân bằng giữa gắn kết và liên kết

Đưa dữ liệu và quy tắc cùng nhau giúp thành phần tự bảo vệ trạng thái, nhưng không có nghĩa là gom mọi quy tắc vào một lớp lớn. Cần giữ ranh giới vừa đủ để một thành phần có một trách nhiệm rõ ràng.

**Gắn kết cao** nghĩa là dữ liệu và hành vi bên trong thành phần cùng phục vụ một mục đích nghiệp vụ. Ví dụ, `Account` giữ số dư và các thao tác thay đổi số dư.

**Liên kết lỏng** nghĩa là các thành phần khác cộng tác qua hợp đồng ổn định, chỉ biết những điều cần thiết. `TransferService` gọi `Account.withdraw` thay vì biết trường `balance` được lưu như thế nào.

Tránh hai cực đoan:

- **Mô hình dữ liệu thụ động:** entity chỉ có getter/setter, còn mọi quy tắc nằm trong nhiều service. Trạng thái dễ bị thay đổi theo nhiều cách không nhất quán.
- **Đối tượng ôm đồm:** một entity chứa cả truy cập mạng, gửi email, ghi log, truy vấn cơ sở dữ liệu và điều phối quy trình. Đối tượng có quá nhiều lý do thay đổi và phụ thuộc hạ tầng.

Hãy giữ quy tắc bảo vệ bất biến gần dữ liệu được bảo vệ. Đưa thao tác lưu trữ, giao tiếp bên ngoài và điều phối use case qua các abstraction riêng khi chúng có vòng đời hoặc lý do thay đổi khác nhau.

## 7. Dependency Inversion và Dependency Injection tại ranh giới

Application service thường cần repository, transaction manager hoặc cổng giao tiếp. Để logic nghiệp vụ không bị khóa vào một thư viện hay cơ sở dữ liệu cụ thể, định nghĩa abstraction theo nhu cầu của use case.

Trong ví dụ chuyển tiền, `TransferService` phụ thuộc vào `AccountRepository` và `TransactionRunner`. Implementation có thể dùng PostgreSQL, một kho dữ liệu khác hoặc fake trong kiểm thử. Đây là cách áp dụng **Dependency Inversion**: logic cấp cao và chi tiết cấp thấp cùng phụ thuộc vào abstraction phù hợp.

**Dependency Injection** cung cấp implementation cần thiết, ví dụ truyền repository và transaction runner qua constructor. Cách này làm rõ các phụ thuộc của service và cho phép thay thế implementation theo môi trường. Việc tiêm dependency không tự động tạo liên kết lỏng nếu abstraction vẫn để lộ schema hoặc kiểu riêng của implementation.

Đối với entity như `Account`, thường không cần tiêm repository hay HTTP client vào bên trong. Entity nên giữ quy tắc nghiệp vụ thuần túy liên quan đến trạng thái của nó; application service điều phối việc tải, lưu và transaction.

## 8. Kiểm thử bất biến tại đúng ranh giới

Kiểm thử nên xác minh rằng trạng thái hợp lệ được duy trì qua những hành vi công khai mà thành phần cung cấp.

### 8.1. Unit test cho đối tượng sở hữu bất biến

Ví dụ với `Account`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class AccountTest {
    @Test
    void withdrawReducesBalanceWhenFundsAreSufficient() {
        Account account = new Account(new BigDecimal("100.00"));

        account.withdraw(new BigDecimal("30.00"));

        assertEquals(0,
            account.balance().compareTo(new BigDecimal("70.00")));
    }

    @Test
    void withdrawRejectsAmountGreaterThanBalance() {
        Account account = new Account(new BigDecimal("20.00"));

        assertThrows(IllegalStateException.class,
            () -> account.withdraw(new BigDecimal("30.00")));

        assertEquals(0,
            account.balance().compareTo(new BigDecimal("20.00")));
    }
}
```

Các bài kiểm thử này xác nhận hành vi của đối tượng và trạng thái sau khi gọi hành vi. Chúng không cần biết đối tượng lưu số dư trong trường nào ngoài giao diện quan sát được.

### 8.2. Kiểm thử application service tại ranh giới

Sử dụng fake repository và transaction runner để kiểm tra `TransferService`:

- Khi chuyển tiền hợp lệ, tài khoản nguồn giảm và tài khoản đích tăng đúng số tiền.
- Khi tài khoản nguồn không đủ tiền, không có thay đổi nào được commit.
- Khi lưu tài khoản đích thất bại, transaction rollback theo hợp đồng.
- Khi hai mã tài khoản giống nhau hoặc số tiền không hợp lệ, use case từ chối trước khi ghi dữ liệu.

### 8.3. Kiểm thử tích hợp cho cơ chế lưu trữ

Unit test không chứng minh transaction của cơ sở dữ liệu hoạt động đúng. Cần kiểm thử tích hợp để xác nhận rollback, isolation, ràng buộc `CHECK` và hành vi đồng thời theo mức bảo đảm hệ thống yêu cầu.

## 9. Vai trò của cơ sở dữ liệu trong bảo vệ bất biến

Đóng gói trong mã ứng dụng không loại bỏ nhu cầu bảo vệ dữ liệu ở tầng lưu trữ. Một số bất biến nên được củng cố bằng constraint:

- `NOT NULL` cho trường bắt buộc.
- `UNIQUE` cho giá trị phải duy nhất.
- `CHECK (balance >= 0)` cho điều kiện số dư không âm nếu schema và nghiệp vụ cho phép biểu diễn như vậy.
- Foreign key để bảo vệ quan hệ tham chiếu.

Constraint là lớp bảo vệ bổ sung, đặc biệt khi có nhiều tiến trình cùng ghi dữ liệu. Tuy nhiên, constraint không thay thế hợp đồng nghiệp vụ. Cơ sở dữ liệu có thể từ chối số dư âm nhưng không tự diễn đạt đầy đủ lý do nghiệp vụ, quyền hạn người dùng hoặc quy trình cần thực hiện khi rút tiền bị từ chối.

Khi có nhiều writer, cần xem xét transaction, khóa hoặc cập nhật có điều kiện để tránh hai yêu cầu đồng thời cùng đọc một trạng thái cũ rồi ghi đè kết quả. Bất biến phải được giữ dưới tải đồng thời, không chỉ trong một luồng thực thi đơn lẻ.

## 10. Quy trình tìm vị trí phù hợp cho dữ liệu và quy tắc

Khi thiết kế hoặc refactor một thành phần, có thể thực hiện theo trình tự:

1. **Viết bất biến thành câu kiểm chứng được.** Ví dụ: “Số dư của tài khoản không bao giờ nhỏ hơn 0”.
2. **Liệt kê dữ liệu tham gia vào bất biến.** Xác định trường, đối tượng và nơi lưu trữ đang giữ dữ liệu đó.
3. **Tìm mọi đường thay đổi trạng thái.** Kiểm tra controller, service, batch, message consumer, job và các module khác.
4. **Xác định chủ sở hữu.** Chọn entity, aggregate hoặc service chịu trách nhiệm kiểm tra và thực hiện thay đổi.
5. **Đóng gói thao tác cập nhật.** Cung cấp hành vi có ý nghĩa nghiệp vụ; hạn chế setter hoặc API cho phép ghi tùy ý.
6. **Đặt transaction đúng phạm vi.** Nếu bất biến liên quan nhiều bản ghi, bảo đảm chúng được cập nhật nhất quán trong ranh giới transaction hoặc quy trình nhất quán phù hợp.
7. **Kiểm thử cả hành vi và ranh giới lưu trữ.** Kiểm tra trạng thái hợp lệ, trường hợp bị từ chối, rollback và cập nhật đồng thời nếu có.

Sau refactor, hãy kiểm tra lại xem có consumer nào còn sửa trực tiếp dữ liệu hoặc lặp lại quy tắc hay không. Nếu có, ranh giới sở hữu chưa được thực thi đầy đủ.

## 11. Checklist tự đánh giá

- Bất biến có được mô tả cụ thể và kiểm chứng được không?
- Dữ liệu tạo nên bất biến có một thành phần sở hữu rõ ràng không?
- Mọi thay đổi trạng thái có đi qua hành vi bảo vệ bất biến không?
- Quy tắc có nằm đúng phạm vi: đối tượng, aggregate, domain policy hay application service?
- Application service có điều phối qua abstraction thay vì sửa trực tiếp nội bộ không?
- Transaction có bao phủ toàn bộ cập nhật cần nhất quán không?
- Có kiểm thử cho trường hợp hợp lệ, bị từ chối, rollback và truy cập đồng thời không?
- Constraint ở tầng lưu trữ có củng cố những điều kiện phù hợp không?

Nếu một quy tắc bị lặp lại ở nhiều nơi hoặc một dữ liệu có nhiều đường ghi không được kiểm soát, hãy xem lại quyền sở hữu và hợp đồng cập nhật trước khi thêm kiểm tra ở một lớp khác.

## Kết luận

Đặt dữ liệu và quy tắc bảo vệ bất biến cùng nhau giúp thành phần kiểm soát trạng thái mà nó sở hữu, giảm cập nhật tùy tiện và hạn chế tác động dây chuyền. Vị trí phù hợp có thể là entity, aggregate root hoặc policy; application service chịu trách nhiệm điều phối và transaction, còn repository và hạ tầng được cung cấp qua abstraction. Kết hợp encapsulation, Dependency Inversion, Dependency Injection, constraint lưu trữ và kiểm thử ranh giới giúp hệ thống giữ được tính nhất quán trong khi các thành phần vẫn cộng tác qua hợp đồng rõ ràng.
