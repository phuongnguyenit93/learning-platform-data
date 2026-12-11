# Đánh giá protected và khả năng can thiệp trạng thái nội bộ

Trong thiết kế hướng đối tượng, từ khóa `protected` thường được dùng để cho phép lớp con truy cập thành viên của lớp cha. Cách mở rộng này có thể hữu ích khi kế thừa là một phần có chủ đích của thiết kế. Tuy nhiên, nếu trường dữ liệu hoặc phương thức nội bộ được đánh dấu `protected` quá rộng, lớp con có thể phụ thuộc vào cách lớp cha lưu trạng thái và tự thay đổi trạng thái đó.

Khi nhiều lớp con dựa vào chi tiết nội bộ, lớp cha khó thay đổi cách triển khai mà không làm hỏng các lớp kế thừa. Quan trọng hơn, lớp con có thể bỏ qua quy tắc mà lớp cha dùng để bảo vệ bất biến. Vì vậy, cần đánh giá `protected` theo cả quyền truy cập, mức độ mở rộng được chủ ý và khả năng can thiệp vào trạng thái.

Trong module thiết kế phần mềm về liên kết lỏng, mục tiêu là giữ hợp đồng cộng tác rõ ràng, giảm tác động dây chuyền khi thay đổi triển khai và dùng encapsulation để bảo vệ trạng thái. Sau bài học, người học có thể giải thích phạm vi truy cập của `protected`, nhận diện rủi ro khi lớp con sửa trạng thái nội bộ, chọn điểm mở rộng an toàn và cân nhắc composition khi kế thừa tạo liên kết quá chặt.

## 1. `protected` cho phép truy cập điều gì?

`protected` là một mức truy cập nằm giữa `private` và `public`, nhưng quy tắc cụ thể phụ thuộc vào ngôn ngữ. Trong Java, thành viên `protected` có thể được truy cập:

- Từ mọi lớp nằm trong cùng package, kể cả lớp không kế thừa lớp khai báo thành viên.
- Từ lớp con ở package khác, theo các giới hạn truy cập dành cho subclass.

Điều này có nghĩa `protected` không chỉ là “private dành cho lớp con”. Trong cùng package, các lớp khác cũng có thể truy cập thành viên `protected`. Ở package khác, lớp con được phép truy cập thành viên kế thừa trong phạm vi của nó; với instance member, quyền truy cập còn phụ thuộc kiểu của biểu thức tham chiếu. Một subclass ở package khác có thể dùng `this.balance`, nhưng không thể tùy ý truy cập `someAccount.balance` nếu `someAccount` chỉ có kiểu lớp cha.

### 1.1. So sánh các mức truy cập trong Java

| Mức truy cập | Cùng lớp | Cùng package | Subclass ở package khác | Lớp bất kỳ ở package khác |
|---|---:|---:|---:|---:|
| `private` | Có | Không | Không | Không |
| Không ghi modifier (package-private) | Có | Có | Không | Không |
| `protected` | Có | Có | Có, theo quy tắc subclass | Không |
| `public` | Có | Có | Có | Có |

Bảng này mô tả thành viên lớp trong Java. Các ngôn ngữ khác có thể định nghĩa `protected` khác; khi áp dụng nguyên tắc thiết kế, hãy kiểm tra quy tắc truy cập của ngôn ngữ đang dùng.

## 2. Vì sao `protected` có thể làm lộ trạng thái nội bộ?

Khi trường dữ liệu được khai báo `protected`, lớp con có thể đọc và ghi trực tiếp trường đó trong phạm vi mà ngôn ngữ cho phép. Lớp con vì vậy biết cách lớp cha biểu diễn trạng thái và có thể tự thực hiện những thay đổi mà lớp cha vốn muốn kiểm soát.

Ví dụ, một tài khoản ngân hàng giữ số dư và cung cấp thao tác rút tiền:

```java
import java.math.BigDecimal;

public class Account {
    protected BigDecimal balance;

    public Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Số dư ban đầu không hợp lệ");
        }
        this.balance = openingBalance;
    }

    public void withdraw(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải dương");
        }
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Không đủ số dư");
        }
        balance = balance.subtract(amount);
    }
}
```

Một lớp con có thể tự trừ phí mà không gọi `withdraw`:

```java
import java.math.BigDecimal;

public class PremiumAccount extends Account {
    public PremiumAccount(BigDecimal openingBalance) {
        super(openingBalance);
    }

    public void chargeMonthlyFee(BigDecimal fee) {
        // Can thiệp trực tiếp vào trạng thái được lớp cha quản lý.
        balance = balance.subtract(fee);
    }
}
```

Nếu `fee` lớn hơn số dư, lớp con có thể làm số dư âm. Lớp cha đã có quy tắc trong `withdraw`, nhưng lớp con bỏ qua quy tắc đó bằng cách ghi trực tiếp vào trường `protected`. Một bất biến của `Account` không còn được bảo vệ tại một nơi duy nhất.

Rủi ro không chỉ là lỗi số dư. Khi lớp con có quyền sửa trường nội bộ, nó có thể bỏ qua ghi lịch sử, kiểm tra hạn mức, phát sự kiện, cập nhật phiên bản hoặc đồng bộ dữ liệu liên quan. Lớp cha khó bảo đảm mọi thay đổi đều tuân thủ cùng một quy trình.

## 3. `protected` tạo ra hợp đồng ngầm với lớp con

Khi một thành viên được mở `protected`, các lớp con có thể bắt đầu dựa vào nó. Dù tài liệu không nói đó là API ổn định, việc sử dụng thực tế biến thành viên đó thành một phần hợp đồng kế thừa.

Các lớp con có thể phụ thuộc vào:

- Tên và kiểu của trường dữ liệu.
- Cách lớp cha biểu diễn trạng thái.
- Thứ tự các phương thức được gọi trong một quy trình.
- Thời điểm trường được khởi tạo hoặc cập nhật.
- Những giả định về giá trị null, giá trị mặc định hoặc trạng thái trung gian.
- Hành vi của phương thức có thể override.

Ví dụ, lớp con giả định `balance` luôn được cập nhật ngay sau mỗi thao tác. Nếu lớp cha thay đổi sang lưu số dư trong một đối tượng `BalanceSnapshot`, hoặc chuyển việc cập nhật sang một repository, lớp con đang truy cập trực tiếp trường cũ sẽ phải sửa theo.

Đây là dạng liên kết chặt giữa lớp cha và các lớp con. Lớp cha không còn tự do thay đổi triển khai vì các lớp con đã phụ thuộc vào chi tiết mà lẽ ra nên được che giấu.

## 4. Quy tắc truy cập Java có một điểm dễ nhầm

Giả sử `Account` nằm trong package `com.example.account`, còn `PremiumAccount` nằm trong package `com.example.premium`.

```java
// package com.example.account;
public class Account {
    protected BigDecimal balance;
}
```

```java
// package com.example.premium;
import com.example.account.Account;

public class PremiumAccount extends Account {
    void adjustOwnBalance(BigDecimal amount) {
        this.balance = this.balance.add(amount); // Được phép qua this.
    }

    void inspectOtherAccount(Account other) {
        // other.balance; // Không được phép trong subclass khác package.
    }
}
```

Trong package khác, subclass có thể truy cập thành viên `protected` được kế thừa qua chính nó hoặc tham chiếu có kiểu phù hợp là subclass. Nó không có quyền tự do truy cập thành viên đó trên mọi instance của lớp cha. Quy tắc này giúp giới hạn phạm vi truy cập, nhưng không loại bỏ vấn đề thiết kế: subclass vẫn có thể can thiệp trực tiếp vào trạng thái của chính nó.

Một điểm nữa cần nhớ: trong cùng package, lớp không kế thừa cũng có thể truy cập thành viên `protected`. Vì vậy, dùng `protected` không phải cách giới hạn truy cập chỉ cho các lớp con.

## 5. Tác động đến encapsulation và bất biến

Encapsulation yêu cầu thành phần sở hữu trạng thái kiểm soát cách trạng thái được đọc và thay đổi. Trường `protected` làm suy yếu nguyên tắc này khi nó cho phép lớp con thay đổi trạng thái mà không đi qua hành vi được kiểm soát.

Hãy xem các bất biến thường bị ảnh hưởng:

| Bất biến | Can thiệp trực tiếp có thể gây ra |
|---|---|
| Số dư không âm | Lớp con trừ tiền mà không kiểm tra số dư |
| Trạng thái đơn hàng chỉ chuyển theo luồng hợp lệ | Lớp con gán trạng thái bỏ qua bước xác nhận |
| Bộ đếm không nhỏ hơn không | Lớp con giảm bộ đếm vượt giới hạn |
| Collection không chứa phần tử trùng | Lớp con thêm trực tiếp vào danh sách nội bộ |
| Mọi thay đổi đều được audit | Lớp con sửa trường nhưng không ghi audit |
| Cache phải được đồng bộ với nguồn dữ liệu | Lớp con thay dữ liệu mà không vô hiệu hóa cache |

Nếu nhiều lớp con có thể thay đổi trạng thái, mỗi lớp có thể tự triển khai quy tắc hơi khác nhau. Khi chính sách thay đổi, nhóm phải tìm và cập nhật tất cả lớp con, đồng thời kiểm tra những lớp có thể đã bỏ qua một bước bảo vệ.

## 6. `protected` field và `protected` method có mức rủi ro khác nhau

Không phải mọi thành viên `protected` đều có cùng tác động.

- **Trường `protected`:** thường rủi ro cao vì cho phép lớp con phụ thuộc trực tiếp vào biểu diễn dữ liệu và có thể ghi tùy ý.
- **Phương thức `protected` chỉ đọc:** có thể công bố một thông tin cần cho lớp con mà không cho phép sửa trạng thái, nhưng vẫn tạo hợp đồng cần duy trì.
- **Phương thức `protected` thay đổi trạng thái:** có thể là một điểm mở rộng có kiểm soát nếu nó bảo vệ bất biến và mục đích được tài liệu hóa rõ.
- **Phương thức `protected` có thể override:** cho phép lớp con thay đổi hành vi trong quy trình của lớp cha; cần xác định rõ điều kiện trước/sau và các bất biến phải giữ.
- **Phương thức `protected final`:** cho phép lớp con gọi hành vi nhưng không override hành vi đó. Nó có thể hữu ích cho thao tác được kiểm soát, nếu hợp đồng và phạm vi thực sự cần thiết.

Vì vậy, câu hỏi không chỉ là “có nên dùng `protected` không?” mà còn là “lớp con cần quyền gì, để làm việc gì, và quyền đó có làm lộ quyết định nội bộ không?”.

## 7. Giảm quyền can thiệp bằng trạng thái `private`

Nếu lớp cha cần tự bảo vệ trạng thái, hãy giữ trường ở phạm vi `private` và công bố hành vi có ý nghĩa nghiệp vụ:

```java
import java.math.BigDecimal;

public class Account {
    private BigDecimal balance;

    public Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Số dư ban đầu không hợp lệ");
        }
        this.balance = openingBalance;
    }

    public BigDecimal balance() {
        return balance;
    }

    public void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    public void withdraw(BigDecimal amount) {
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

Lớp con có thể gọi `deposit` và `withdraw`, nhưng không thể gán trực tiếp `balance`. Quy tắc kiểm tra nằm tại nơi sở hữu trạng thái. Getter chỉ cung cấp giá trị đọc; nó không trả về một tham chiếu mutable cho phép bên ngoài thay đổi trạng thái.

Đổi `protected` thành `private` có thể làm hỏng các lớp con đang truy cập trường đó. Khi refactor, cần xác định các điểm sử dụng và thay chúng bằng hành vi công khai hoặc một extension point có kiểm soát. Không nên giữ trường `protected` chỉ để tránh sửa lớp con nếu điều đó tiếp tục làm lộ trạng thái.

## 8. Khi nào phương thức `protected` là điểm mở rộng hợp lý?

Kế thừa có thể được dùng để cho phép lớp con tùy biến một bước cụ thể mà không truy cập trạng thái nội bộ. Ví dụ, lớp xuất báo cáo có thể kiểm soát toàn bộ quy trình, nhưng cho lớp con định nghĩa cách tạo nội dung:

```java
public abstract class ReportExporter {
    public final byte[] export(Report report) {
        validate(report);
        byte[] content = render(report);
        return addStandardHeader(content);
    }

    protected abstract byte[] render(Report report);

    private void validate(Report report) {
        if (report == null) {
            throw new IllegalArgumentException("Báo cáo không hợp lệ");
        }
    }

    private byte[] addStandardHeader(byte[] content) {
        // Bổ sung header chuẩn...
        return content;
    }
}
```

Ở đây, `render` là điểm mở rộng được chủ ý. Lớp con nhận dữ liệu cần thiết qua tham số và trả kết quả. Nó không được sửa trực tiếp trạng thái nội bộ của exporter hoặc bỏ qua bước kiểm tra và bổ sung header do lớp cha kiểm soát.

Một điểm mở rộng tốt cần có hợp đồng rõ ràng:

- Mô tả mục đích và thời điểm phương thức được gọi.
- Xác định dữ liệu đầu vào và dạng kết quả mong đợi.
- Nêu rõ điều kiện trước và sau, lỗi có thể phát sinh và bất biến phải giữ.
- Không yêu cầu lớp con dựa vào thứ tự cập nhật các trường nội bộ.
- Chỉ mở những điểm tùy biến thực sự cần thiết.

Không gọi phương thức có thể override từ constructor của lớp cha nếu hành vi lớp con có thể phụ thuộc vào trạng thái chưa khởi tạo. Việc dispatch đến lớp con trước khi constructor của lớp con hoàn tất có thể tạo lỗi khó phát hiện.

## 9. Khi nào nên chọn composition thay cho `protected`?

Nếu mục tiêu là thay đổi một chính sách hoặc thuật toán, composition thường tạo ranh giới rõ hơn so với cho lớp con truy cập trạng thái của lớp cha.

Ví dụ, thay vì tạo `PremiumAccount` để ghi đè hoặc sửa trực tiếp cách tính phí trong `Account`, có thể tách chính sách tính phí:

```java
import java.math.BigDecimal;

interface WithdrawalFeePolicy {
    BigDecimal feeFor(BigDecimal amount);
}

class StandardWithdrawalFee implements WithdrawalFeePolicy {
    @Override
    public BigDecimal feeFor(BigDecimal amount) {
        return new BigDecimal("2.00");
    }
}

class NoWithdrawalFee implements WithdrawalFeePolicy {
    @Override
    public BigDecimal feeFor(BigDecimal amount) {
        return BigDecimal.ZERO;
    }
}

class WithdrawalService {
    private final WithdrawalFeePolicy feePolicy;

    WithdrawalService(WithdrawalFeePolicy feePolicy) {
        this.feePolicy = feePolicy;
    }

    void withdraw(Account account, BigDecimal amount) {
        BigDecimal fee = feePolicy.feeFor(amount);
        account.withdraw(amount.add(fee));
    }
}
```

`Account` tiếp tục bảo vệ số dư qua `withdraw`. `WithdrawalService` kết hợp tài khoản với một chính sách phí được cung cấp qua abstraction. Có thể thay chính sách mà không cần lớp con truy cập trường `balance`.

Đây cũng là cách áp dụng **Dependency Inversion**: `WithdrawalService` phụ thuộc vào hợp đồng `WithdrawalFeePolicy`, còn các chính sách cụ thể triển khai hợp đồng đó. **Dependency Injection** cung cấp `StandardWithdrawalFee`, `NoWithdrawalFee` hoặc một policy khác qua constructor. Trong kiểm thử, có thể truyền fake policy để kiểm tra quy trình rút tiền mà không cần tạo subclass chỉ để thay đổi cách tính phí.

Composition phù hợp khi biến thể là một hành vi có thể thay thế độc lập, khi các lớp con chỉ khác nhau ở một vài chính sách, hoặc khi kế thừa buộc lớp con phải hiểu quá nhiều về cấu trúc nội bộ của lớp cha. Kế thừa vẫn có thể hợp lý khi quan hệ “is-a” thực sự và hợp đồng lớp cha được thiết kế cho mở rộng.

## 10. Đánh giá một thiết kế dùng `protected`

Khi xem xét một trường hoặc phương thức `protected`, hãy đánh giá theo các câu hỏi:

| Câu hỏi | Nếu câu trả lời là “có” |
|---|---|
| Lớp con có thể ghi trực tiếp trạng thái không? | Xem xét chuyển trường thành `private` và cung cấp hành vi có kiểm soát. |
| Trạng thái có tham gia vào bất biến nghiệp vụ không? | Chủ sở hữu cần kiểm soát mọi đường thay đổi. |
| Lớp con có cần biết kiểu dữ liệu nội bộ không? | Có thể đang lộ biểu diễn và tạo phụ thuộc khi thay đổi. |
| Phương thức có thể override có ảnh hưởng quy trình cốt lõi không? | Xác định hợp đồng mở rộng và bảo vệ các bước bắt buộc. |
| Nhiều lớp con có dùng cùng một chi tiết không được tài liệu hóa không? | Chi tiết đó đã trở thành hợp đồng ngầm khó thay đổi. |
| Có thể thay biến thể bằng một policy hoặc collaborator không? | Composition có thể giảm liên kết và đơn giản hóa kiểm thử. |

Không nên chỉ đếm số thành viên `protected`. Một lớp có một trường `protected` quan trọng như `balance` vẫn có thể tạo rủi ro lớn hơn lớp có nhiều hook `protected` được thiết kế và tài liệu hóa rõ ràng.

## 11. Kiểm thử để bảo vệ trạng thái và hợp đồng kế thừa

Kiểm thử cần bao phủ cả bất biến của lớp cha và hành vi mà lớp con được phép mở rộng.

1. **Unit test cho lớp cha:** xác minh các thao tác công khai luôn giữ bất biến, bao gồm dữ liệu không hợp lệ và biên số lượng.
2. **Test cho lớp con:** xác minh lớp con không tạo trạng thái không hợp lệ và tuân thủ hợp đồng lớp cha.
3. **Contract test cho hierarchy:** nếu nhiều implementation kế thừa cùng lớp cha, chạy chung bộ kiểm thử hành vi để xác minh các bảo đảm được giữ.
4. **Test extension point:** xác minh hook được gọi đúng thời điểm, nhận đúng đầu vào và không thể bỏ qua các bước bắt buộc của quy trình.
5. **Test composition policy:** thay policy bằng fake để kiểm tra hành vi mà không cần subclass truy cập trạng thái nội bộ.

Không nên kiểm thử bằng cách đọc trực tiếp trường `protected` chỉ để xác minh một chi tiết triển khai. Hãy kiểm tra trạng thái qua hành vi công khai hoặc kết quả quan sát được mà hợp đồng cam kết.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Đặt mọi trường thành `protected` để lớp con tiện dùng | Lớp con có thể sửa trạng thái và phụ thuộc biểu diễn nội bộ | Mặc định dùng `private`; chỉ mở API cần thiết |
| Nghĩ `protected` chỉ cho lớp con truy cập | Trong Java, lớp cùng package cũng có thể truy cập | Xem xét cả phạm vi package và subclass |
| Dùng getter trả về collection mutable | Lớp con có thể sửa dữ liệu qua tham chiếu | Trả bản sao/read-only view hoặc cung cấp hành vi cụ thể |
| Cho phép override phương thức bảo vệ bất biến | Lớp con có thể thay đổi quy tắc cốt lõi | Dùng phương thức không override được cho bước bắt buộc và hook có hợp đồng riêng |
| Gọi hook overridable trong constructor | Lớp con chạy khi trạng thái chưa khởi tạo đầy đủ | Không gọi phương thức có thể override trong constructor |
| Dùng kế thừa chỉ để thay một thuật toán | Lớp con bị gắn với cấu trúc lớp cha | Cân nhắc composition và policy/interface |

## 13. Quy trình rà soát và refactor

Khi phát hiện `protected` cho phép can thiệp vào trạng thái nội bộ, hãy thực hiện:

1. **Xác định thành viên được mở.** Ghi rõ trường, phương thức, package và các lớp con đang sử dụng.
2. **Xác định bất biến liên quan.** Làm rõ điều kiện nào có thể bị phá vỡ nếu lớp con ghi trực tiếp.
3. **Tìm mọi đường đọc/ghi.** Phân biệt truy cập chỉ đọc với thay đổi trạng thái và hành vi override.
4. **Chọn hợp đồng cần thiết.** Xác định lớp con thực sự cần thao tác hoặc thông tin nào để mở rộng.
5. **Đóng gói trạng thái.** Chuyển trường sang `private`; cung cấp phương thức có ý nghĩa nghiệp vụ hoặc hook hẹp, được tài liệu hóa.
6. **Cân nhắc composition.** Nếu lớp con chỉ thay đổi một chính sách, tách policy hoặc collaborator qua interface.
7. **Kiểm thử hierarchy và consumer.** Xác minh bất biến, hành vi lớp con và khả năng thay đổi triển khai mà không làm hỏng consumer.

Không xóa `protected` một cách máy móc nếu nó là extension point được thiết kế có chủ đích và có consumer hợp lệ. Hãy thu hẹp quyền đúng với nhu cầu và giữ hợp đồng rõ ràng.

## 14. Checklist tự đánh giá

- Trường `protected` có thật sự cần được lớp con truy cập không?
- Thành viên có đang làm lộ cách biểu diễn trạng thái không?
- Lớp cùng package có quyền truy cập ngoài dự kiến không?
- Lớp con có thể bỏ qua validation, audit hoặc cập nhật liên quan không?
- Phương thức `protected` có hợp đồng mở rộng rõ ràng không?
- Bước bảo vệ bất biến có được giữ không thể override khi cần không?
- Có tránh gọi hook overridable từ constructor không?
- Composition hoặc policy có thể thay thế quan hệ kế thừa quá chặt không?
- Kiểm thử có xác minh hành vi thay vì chi tiết trường nội bộ không?

## Kết luận

`protected` có thể hỗ trợ mở rộng qua kế thừa, nhưng cũng mở rộng bề mặt phụ thuộc và cho phép lớp con can thiệp vào trạng thái mà lớp cha cần bảo vệ. Trường `protected` đặc biệt rủi ro khi dữ liệu tham gia vào bất biến; phương thức `protected` cũng cần hợp đồng rõ nếu lớp con được phép gọi hoặc override. Hãy ưu tiên trạng thái `private`, công bố hành vi có kiểm soát, chỉ mở hook thực sự cần thiết và dùng composition khi biến thể có thể được biểu diễn bằng policy hoặc collaborator. Kết hợp kiểm thử bất biến và hợp đồng kế thừa giúp giảm liên kết chặt, giữ quyền sở hữu trạng thái và cải thiện khả năng bảo trì.
