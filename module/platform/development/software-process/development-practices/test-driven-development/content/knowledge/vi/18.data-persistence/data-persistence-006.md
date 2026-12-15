# Kiểm tra giao dịch, hoàn tác và tính nhất quán theo hành vi mong muốn

Trong ứng dụng có lưu trữ dữ liệu, một hành động nghiệp vụ thường gồm nhiều thao tác ghi. Chuyển tiền cần trừ số dư tài khoản nguồn, cộng số dư tài khoản đích và ghi nhận giao dịch. Đặt hàng có thể cần lưu đơn hàng, trừ tồn kho và tạo bản ghi thanh toán. Nếu một bước thất bại sau khi bước trước đã ghi dữ liệu, hệ thống có thể rơi vào trạng thái dở dang.

Test-Driven Development (TDD) giúp mô tả trước những gì phải xảy ra trong cả trường hợp thành công và thất bại. Ta viết kiểm thử cho kết quả nghiệp vụ, chạy để quan sát Red, triển khai ranh giới giao dịch tối thiểu để đạt Green, rồi refactor khi cấu trúc đã rõ. Với dữ liệu bền vững, kiểm thử cần xác nhận cả trạng thái sau commit, trạng thái sau rollback và các bất biến phải luôn đúng.

Bài này dùng ví dụ chuyển tiền giữa hai tài khoản. Mục tiêu là kiểm tra tính nguyên tử của giao dịch, khả năng hoàn tác khi một thao tác ghi thất bại và tính nhất quán của dữ liệu sau mỗi kết quả.

## 1. Xác định hành vi và bất biến trước khi viết test

Trước khi chọn API hoặc annotation transaction, hãy diễn đạt quy tắc nghiệp vụ thành những điều có thể quan sát và kiểm tra.

Với ví dụ chuyển tiền, giả sử nghiệp vụ quy định:

1. Số tiền chuyển phải lớn hơn 0.
2. Tài khoản nguồn và tài khoản đích phải tồn tại và khác nhau.
3. Tài khoản nguồn phải có đủ số dư.
4. Khi chuyển thành công, số dư nguồn giảm đúng số tiền và số dư đích tăng đúng số tiền.
5. Tổng số dư của hai tài khoản không thay đổi trong giao dịch chuyển nội bộ.
6. Một giao dịch thành công có đúng một bản ghi lịch sử.
7. Nếu bất kỳ thao tác ghi nào trong giao dịch thất bại, mọi thay đổi thuộc giao dịch đó phải được hoàn tác.
8. Giao dịch thất bại không được để lại bản ghi chuyển tiền thành công.

Đây là hợp đồng giả định cho bài học. Hệ thống thực tế cần làm rõ phí, hạn mức, tiền tệ, tài khoản bị khóa, giao dịch lặp, xử lý đồng thời và quy tắc làm tròn trước khi viết assertion.

### Bất biến dữ liệu

Bất biến (invariant) là điều kiện phải đúng trước và sau mỗi thao tác nghiệp vụ đã hoàn tất. Ví dụ:

- Số dư không được âm.
- Mỗi mã giao dịch là duy nhất.
- Tài khoản trong bản ghi giao dịch phải tồn tại.
- Một lần chuyển thành công phải có một khoản ghi nợ và một khoản ghi có tương ứng.
- Tổng số tiền ghi nợ và ghi có phải cân bằng trong cùng loại tiền.

Không phải bất biến nào cũng có thể được bảo vệ chỉ bằng một câu lệnh SQL. Ràng buộc như `CHECK`, `UNIQUE` và khóa ngoại nên được đặt trong database khi phù hợp; quy tắc nghiệp vụ liên quan đến nhiều bản ghi cần được thực thi trong một transaction hoặc cơ chế nhất quán tương ứng.

## 2. Lập test list cho transaction và rollback

Danh sách dưới đây giúp xác định các trường hợp cần kiểm tra trước khi triển khai:

| ID | Tình huống | Kết quả mong đợi | Ưu tiên |
|---|---|---|---|
| TX01 | Chuyển tiền hợp lệ | Nguồn giảm, đích tăng, có một lịch sử giao dịch | P0 |
| TX02 | Số tiền bằng 0 hoặc âm | Từ chối, dữ liệu không đổi | P0 |
| TX03 | Nguồn không đủ số dư | Từ chối, không ghi nợ hoặc ghi có | P0 |
| TX04 | Tài khoản đích không tồn tại | Từ chối, số dư nguồn không đổi | P0 |
| TX05 | Hai tài khoản giống nhau | Từ chối theo hợp đồng | P1 |
| TX06 | Ghi nợ thành công nhưng ghi có thất bại | Rollback phần ghi nợ | P0 |
| TX07 | Ghi số dư thành công nhưng ghi lịch sử thất bại | Rollback toàn bộ thay đổi liên quan | P0 |
| TX08 | Hai yêu cầu đồng thời dùng cùng số dư nguồn | Không chi tiêu vượt số dư; bất biến vẫn đúng | P0 |
| TX09 | Gửi lại cùng mã yêu cầu | Không tạo giao dịch hoặc ghi nợ trùng | P1 |
| TX10 | Đọc dữ liệu sau khi service trả về thành công | Kết quả đã commit và có thể đọc từ transaction mới | P0 |

Không nhất thiết triển khai tất cả test cùng lúc. Bắt đầu từ luồng thành công, sau đó thêm trường hợp từ chối, lỗi giữa chừng và cạnh tranh đồng thời theo rủi ro.

## 3. Hiểu transaction qua hành vi, không chỉ annotation

Transaction gom nhiều thao tác dữ liệu thành một đơn vị công việc. Các thuộc tính ACID thường được dùng để mô tả hành vi của transaction:

- **Atomicity (Tính nguyên tử):** hoặc tất cả thay đổi trong transaction được commit, hoặc tất cả bị rollback.
- **Consistency (Tính nhất quán):** transaction đưa dữ liệu từ trạng thái hợp lệ này sang trạng thái hợp lệ khác, giữ các ràng buộc và bất biến đã định nghĩa.
- **Isolation (Tính cô lập):** các transaction đồng thời không được quan sát hoặc gây ra những trạng thái trung gian trái với mức cô lập được chọn.
- **Durability (Tính bền vững):** sau khi commit thành công, dữ liệu được database bảo đảm lưu bền theo cấu hình và cam kết của hệ thống.

Các mức isolation và chi tiết thực thi có thể khác nhau giữa database. Không nên giả định mọi hệ quản trị xử lý mọi tình huống giống hệt nhau. Hãy viết kiểm thử trên loại database mà ứng dụng hỗ trợ và xác nhận hành vi quan trọng ở đúng môi trường.

Một annotation như `@Transactional` chỉ là cách yêu cầu framework quản lý ranh giới giao dịch. Bằng chứng quan trọng vẫn là trạng thái dữ liệu sau khi service thành công hoặc thất bại.

## 4. Thiết kế ranh giới giao dịch quanh một hành vi nghiệp vụ

Transaction nên bao trọn các thao tác ghi cần cùng thành công hoặc cùng thất bại. Ví dụ chuyển tiền:

```text
Transfer request
       |
       v
Validate amount and accounts
       |
       v
Begin transaction
       |
       v
Read and lock source/destination
       |
       v
Debit source account
       |
       v
Credit destination account
       |
       v
Insert transfer history
       |
       v
Commit transaction

Any write failure -> Rollback all writes
```

Nếu trừ tiền, cộng tiền và ghi lịch sử là một hành vi không thể tách rời theo nghiệp vụ, chúng cần cùng ranh giới transaction. Nếu ghi lịch sử thất bại mà số dư vẫn thay đổi, dữ liệu sẽ không phản ánh đúng một giao dịch hoàn chỉnh.

Không nên mở transaction quá sớm hoặc giữ transaction trong khi chờ thao tác mạng dài. Transaction dài làm tăng thời gian giữ khóa, giảm khả năng xử lý đồng thời và dễ gây timeout. Các lời gọi đến dịch vụ bên ngoài cần được xử lý bằng thiết kế phù hợp như transactional outbox, saga hoặc cơ chế bù trừ; rollback database không thể tự hoàn tác email đã gửi hoặc khoản thanh toán đã được hệ thống khác chấp nhận.

## 5. Ví dụ schema có ràng buộc dữ liệu

Một schema minh họa có thể gồm bảng tài khoản và bảng lịch sử chuyển tiền:

```sql
CREATE TABLE account (
    account_id VARCHAR(40) PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_account_balance_nonnegative CHECK (balance >= 0)
);

CREATE TABLE transfer_record (
    transfer_id VARCHAR(40) PRIMARY KEY,
    source_account_id VARCHAR(40) NOT NULL REFERENCES account(account_id),
    destination_account_id VARCHAR(40) NOT NULL REFERENCES account(account_id),
    amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT ck_transfer_amount_positive CHECK (amount > 0),
    CONSTRAINT ck_transfer_accounts_different
        CHECK (source_account_id <> destination_account_id)
);
```

Ràng buộc ở database là lớp bảo vệ cuối cùng cho dữ liệu được lưu. Validation trong ứng dụng vẫn cần thiết để trả lỗi nghiệp vụ rõ ràng và tránh thực hiện thao tác không cần thiết. Tuy nhiên, validation trước khi ghi không thay thế constraint: hai transaction đồng thời vẫn có thể vượt qua cùng một lần kiểm tra trước khi ghi.

Các kiểu dữ liệu, cú pháp constraint và hành vi timestamp có thể cần điều chỉnh theo database cụ thể. Khi kiểm thử integration, hãy dùng cùng họ database hoặc một môi trường tương thích với database production.

## 6. Viết test đầu tiên cho chuyển tiền thành công

Test đầu tiên xác nhận hành vi cơ bản: tài khoản nguồn có đủ tiền, tài khoản đích tồn tại, và sau khi service trả về thành công thì cả hai số dư cùng thay đổi.

Ví dụ dưới đây dùng Spring Boot, JUnit 5 và `JdbcTemplate` trong một integration test với database thử nghiệm. Các đối tượng `TransferService` và repository là thành phần của ứng dụng.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class TransferTransactionIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired TransferService transferService;

    @BeforeEach
    void seedAccounts() {
        jdbc.update("DELETE FROM transfer_record");
        jdbc.update("DELETE FROM account");
        jdbc.update("INSERT INTO account(account_id, balance, version) VALUES (?, ?, 0)",
                "A-100", new BigDecimal("100.00"));
        jdbc.update("INSERT INTO account(account_id, balance, version) VALUES (?, ?, 0)",
                "B-200", new BigDecimal("20.00"));
    }

    @Test
    void transfersMoneyAndPersistsOneRecord() {
        transferService.transfer("TX-001", "A-100", "B-200",
                new BigDecimal("30.00"));

        assertEquals(new BigDecimal("70.00"), balanceOf("A-100"));
        assertEquals(new BigDecimal("50.00"), balanceOf("B-200"));
        assertEquals(1, countTransfers("TX-001"));
    }

    private BigDecimal balanceOf(String accountId) {
        return jdbc.queryForObject(
                "SELECT balance FROM account WHERE account_id = ?",
                BigDecimal.class, accountId);
    }

    private int countTransfers(String transferId) {
        return jdbc.queryForObject(
                "SELECT COUNT(*) FROM transfer_record WHERE transfer_id = ?",
                Integer.class, transferId);
    }
}
```

Test này minh họa fixture database và kiểm tra trạng thái sau hành động. Trong dự án thật, nên tránh `DELETE` toàn bảng nếu database được dùng chung; dùng schema riêng cho test, database/container riêng hoặc mã định danh duy nhất theo test. Có thể dùng migration để tạo schema và fixture helper để làm rõ dữ liệu ban đầu.

Khi viết test này theo TDD, trước tiên hãy tạo API `transfer(...)` và các assertion. Chạy test để thấy nó thất bại vì hành vi chưa có hoặc kết quả chưa đúng. Sau đó triển khai logic chuyển tiền và transaction cho đến khi test xanh.

## 7. Kiểm tra rollback khi thao tác giữa transaction thất bại

Một test rollback có giá trị phải chứng minh dữ liệu đã ghi ở bước trước không còn sau khi bước sau thất bại. Chỉ kiểm tra rằng service ném ngoại lệ là chưa đủ; cần đọc lại số dư và lịch sử giao dịch sau khi transaction kết thúc.

Một cách tạo lỗi tích hợp có ý nghĩa là gây vi phạm ràng buộc duy nhất khi lưu lịch sử chuyển tiền. Ví dụ, đã có `transfer_id = TX-DUP`, rồi yêu cầu mới cũng dùng mã đó. Nếu service đã ghi nợ và ghi có trước khi chèn lịch sử, constraint `PRIMARY KEY` sẽ làm câu lệnh cuối thất bại. Transaction cần rollback cả hai cập nhật số dư.

```java
import org.springframework.dao.DuplicateKeyException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rollsBackBothBalancesWhenTransferRecordInsertFails() {
    // Arrange: tạo sẵn mã giao dịch trùng để insert cuối cùng vi phạm PK.
    jdbc.update("INSERT INTO transfer_record " +
            "(transfer_id, source_account_id, destination_account_id, amount, created_at) " +
            "VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
            "TX-DUP", "A-100", "B-200", new BigDecimal("1.00"));

    // Act + Assert: lỗi database được chuyển thành ngoại lệ ở tầng ứng dụng.
    assertThrows(DuplicateKeyException.class, () ->
            transferService.transfer("TX-DUP", "A-100", "B-200",
                    new BigDecimal("30.00")));

    // Assert: đọc lại sau khi lời gọi service đã kết thúc transaction.
    assertEquals(new BigDecimal("100.00"), balanceOf("A-100"));
    assertEquals(new BigDecimal("20.00"), balanceOf("B-200"));
    assertEquals(1, countTransfers("TX-DUP"));
}
```

Test minh họa giả định service thực hiện các cập nhật số dư trước khi chèn bản ghi lịch sử và không kiểm tra trùng mã trước khi bắt đầu transaction. Trong hệ thống thật, có thể kiểm tra idempotency sớm hơn; khi đó cần một cách khác để buộc lỗi xảy ra sau thao tác ghi đầu tiên, chẳng hạn một ràng buộc hợp lệ khác hoặc test hook ở tầng persistence. Mục đích là xác nhận rollback ở ranh giới database, không phải khuyến khích thiết kế thứ tự ghi thiếu an toàn.

Không đặt test này trong một transaction do chính test quản lý nếu mục tiêu là kiểm tra ranh giới commit/rollback của service. Nếu test framework tự mở transaction bao quanh test, lời gọi service có thể tham gia transaction bên ngoài và test có thể chỉ quan sát rollback cuối test thay vì ranh giới mà ứng dụng thực sự sử dụng. Hãy bảo đảm service chạy trong transaction riêng theo cấu hình ứng dụng và truy vấn trạng thái sau khi lời gọi đã kết thúc.

## 8. Tránh nhầm lẫn giữa test rollback và test-managed transaction

Nhiều framework có thể tự mở transaction cho mỗi test và rollback sau khi test hoàn tất. Cách này tiện để dọn dữ liệu, nhưng có thể che khuất hành vi commit thật của service.

Với Spring Test, `@Transactional` trên phương thức hoặc lớp test thường khiến test chạy trong transaction do test quản lý và rollback khi kết thúc. Điều này hữu ích cho test đọc/ghi đơn giản, nhưng cần thận trọng khi kiểm tra:

- Service có commit đúng khi hoàn tất không.
- Transaction của service có rollback khi exception xảy ra không.
- `REQUIRES_NEW` hoặc transaction độc lập có tác động như dự kiến không.
- Dữ liệu có thể đọc được từ một connection hoặc transaction mới sau lời gọi không.

Đối với các hành vi trên, thường nên để service sở hữu transaction và không bọc test bằng transaction ngoài. Dọn dữ liệu bằng fixture riêng, schema riêng hoặc cleanup rõ ràng. Nếu buộc phải dùng test-managed transaction, hãy hiểu rõ propagation và xác nhận test đang đo đúng ranh giới cần thiết.

Trong Spring, mặc định transaction thường được đánh dấu rollback khi phương thức transactional kết thúc bằng `RuntimeException` hoặc `Error`; checked exception không tự động kích hoạt rollback theo mặc định. Nếu nghiệp vụ yêu cầu rollback cho một checked exception, cần cấu hình quy tắc như `rollbackFor` và viết test xác nhận hành vi đó. Quy tắc rollback của framework có thể được tùy chỉnh, vì vậy hãy kiểm tra cấu hình thực tế thay vì chỉ dựa vào annotation.

## 9. Kiểm tra rollback ở nhiều điểm lỗi

Transaction có thể thất bại ở nhiều thời điểm. Test list nên bao gồm các lỗi quan trọng theo thứ tự thao tác:

| Điểm lỗi | Điều cần xác nhận sau rollback |
|---|---|
| Đọc tài khoản nguồn thất bại | Không có dữ liệu nào bị thay đổi |
| Tài khoản đích không tồn tại | Không ghi nợ tài khoản nguồn |
| Cập nhật số dư nguồn thất bại | Không ghi có tài khoản đích |
| Cập nhật số dư đích thất bại | Số dư nguồn được phục hồi |
| Ghi lịch sử giao dịch thất bại | Cả hai số dư được phục hồi và không có bản ghi thành công mới |
| Commit thất bại | Không coi thao tác là thành công; xác minh trạng thái thực tế theo khả năng phục hồi của database |

Không cần kiểm tra mọi lỗi kỹ thuật có thể tưởng tượng. Chọn điểm lỗi đại diện cho rủi ro nghiệp vụ và các ranh giới ghi quan trọng. Nếu muốn xác nhận rollback sau một thao tác cụ thể, lỗi phải được kích hoạt sau khi thao tác đó đã thực sự tham gia transaction.

## 10. Consistency: kiểm tra bất biến trước và sau giao dịch

Một test chỉ kiểm tra hai số dư riêng lẻ có thể bỏ sót một số lỗi. Hãy kiểm tra các bất biến tổng thể:

- Tổng số dư trước và sau chuyển tiền bằng nhau.
- Không tài khoản nào có số dư âm.
- Số bản ghi giao dịch thành công tương ứng với số lần chuyển thành công.
- Mỗi bản ghi có tài khoản nguồn, đích hợp lệ và số tiền dương.
- Không có bản ghi thành công khi transaction bị rollback.

Ví dụ, có thể tạo helper tính tổng số dư của hai tài khoản và xác nhận nó không thay đổi:

```java
private BigDecimal totalBalance() {
    return jdbc.queryForObject(
            "SELECT SUM(balance) FROM account WHERE account_id IN (?, ?)",
            BigDecimal.class, "A-100", "B-200");
}

@Test
void preservesTotalBalanceAfterSuccessfulTransfer() {
    BigDecimal before = totalBalance();

    transferService.transfer("TX-TOTAL", "A-100", "B-200",
            new BigDecimal("30.00"));

    assertEquals(0, before.compareTo(totalBalance()));
}
```

`compareTo` được dùng để so sánh giá trị số mà không yêu cầu scale giống nhau. Với các assertion kiểm tra định dạng tiền, có thể kiểm tra scale riêng.

Database constraints bảo vệ các bất biến đơn giản như số dư không âm, khóa ngoại và mã giao dịch duy nhất. Các bất biến nhiều bản ghi hoặc nhiều bước cần được bảo vệ bởi transaction, khóa phù hợp hoặc chiến lược đồng thời. Một test xanh chỉ chứng minh những trường hợp đã kiểm tra; hãy xác định bất biến nào phải được đảm bảo cho mọi đường đi.

## 11. Kiểm tra cập nhật đồng thời và isolation

Hai yêu cầu chuyển tiền có thể cùng đọc một số dư trước khi một yêu cầu kịp ghi. Nếu cả hai đều thấy đủ tiền và cùng trừ số dư mà không có cơ chế bảo vệ, hệ thống có thể chi tiêu vượt số dư hoặc ghi đè cập nhật.

Các chiến lược thường dùng:

- **Pessimistic locking:** khóa bản ghi khi đọc để transaction khác phải chờ, ví dụ `SELECT ... FOR UPDATE` nếu database hỗ trợ và repository sử dụng đúng transaction.
- **Optimistic locking:** dùng cột version; câu lệnh cập nhật chỉ thành công nếu version vẫn bằng giá trị đã đọc. Nếu không, transaction phải retry hoặc báo xung đột theo hợp đồng.
- **Constraint và isolation:** dùng constraint database cùng mức isolation phù hợp để ngăn trạng thái không hợp lệ.
- **Idempotency key:** nhận diện yêu cầu lặp để cùng một yêu cầu không tạo nhiều giao dịch.

Ví dụ cập nhật optimistic locking:

```sql
UPDATE account
SET balance = ?, version = version + 1
WHERE account_id = ? AND version = ?;
```

Nếu số dòng được cập nhật là 0, dữ liệu đã thay đổi kể từ lúc đọc hoặc tài khoản không còn tồn tại. Ứng dụng cần phân biệt hai trường hợp nếu hợp đồng yêu cầu và xử lý xung đột một cách rõ ràng.

Kiểm thử đồng thời cần tạo sự cạnh tranh có kiểm soát, chẳng hạn hai thread cùng cố gắng chuyển số tiền lớn hơn một nửa số dư. Assertion nên tập trung vào bất biến cuối cùng: không âm, tổng tiền không đổi và không có nhiều giao dịch thành công hơn điều kiện cho phép. Không dựa vào `Thread.sleep` tùy tiện hoặc giả định thread nào thắng.

Mức isolation `READ COMMITTED`, `REPEATABLE READ` hay `SERIALIZABLE` có hành vi và chi phí khác nhau theo database. Chọn mức dựa trên bất biến cần bảo vệ, rồi kiểm thử trên database thật hoặc container tương thích; không suy luận tính an toàn chỉ từ tên mức isolation.

## 12. Giao dịch database không tự rollback tác động bên ngoài

Một transaction database chỉ quản lý tài nguyên tham gia transaction đó. Nếu trong cùng luồng xử lý ứng dụng đã gửi email, gọi API thanh toán hoặc publish message ra broker, rollback database không tự thu hồi tác động bên ngoài.

Ví dụ, nếu service trừ tiền, lưu đơn hàng rồi gửi email xác nhận; nếu gửi email thành công nhưng commit database thất bại, người dùng có thể nhận thông báo cho một đơn hàng không tồn tại.

Một cách xử lý phổ biến là **Transactional Outbox**:

1. Trong cùng transaction, lưu thay đổi nghiệp vụ và một bản ghi outbox mô tả sự kiện cần gửi.
2. Commit transaction. Nếu rollback, cả dữ liệu nghiệp vụ và bản ghi outbox đều không tồn tại.
3. Một tiến trình riêng đọc outbox và gửi message đến broker hoặc dịch vụ bên ngoài.
4. Đánh dấu sự kiện đã gửi hoặc retry theo chính sách; consumer cần xử lý idempotent vì message có thể được gửi lại.

Test nên xác nhận dữ liệu nghiệp vụ và outbox được commit cùng nhau, và cả hai cùng biến mất khi transaction rollback. Một integration test riêng kiểm tra dispatcher gửi sự kiện; không cần gọi dịch vụ bên ngoài trong test của transaction database.

Nếu nghiệp vụ cần gọi nhiều hệ thống độc lập, saga và hành động bù trừ có thể phù hợp hơn một transaction database dài. Hãy mô tả rõ trạng thái trung gian và kết quả bù trừ trong test list.

## 13. Tổ chức fixture và cleanup cho kiểm thử persistence

Integration test cần dữ liệu ban đầu ổn định và không ảnh hưởng đến test khác.

- Dùng database hoặc schema riêng cho test; ưu tiên container/database ephemeral trong CI nếu dự án hỗ trợ.
- Tạo dữ liệu với ID riêng theo test hoặc theo lần chạy.
- Dùng migration thật để xác nhận schema và constraint tương thích.
- Xóa đúng bản ghi do test tạo, theo thứ tự phụ thuộc khóa ngoại.
- Tránh `TRUNCATE` hoặc reset database dùng chung.
- Không để test phụ thuộc thứ tự chạy hoặc trạng thái do test trước tạo.
- Nếu test kiểm tra commit/rollback, không để transaction ngoài của test che khuất ranh giới cần đo.

Có thể dùng `@Sql`, repository fixture hoặc builder để chuẩn bị dữ liệu. Tuy nhiên, cần hiểu transaction mà cơ chế fixture sử dụng. Nếu setup chạy trong một transaction khác với transaction của service, dữ liệu phải được commit hoặc chia sẻ đúng cách để service nhìn thấy.

## 14. Quy trình TDD cho transaction và tính nhất quán

Một cách thực hành theo từng vòng:

1. **Viết test cho luồng thành công:** xác nhận số dư nguồn, số dư đích và lịch sử giao dịch sau khi service trả về.
2. **Chạy Red:** xác nhận test thất bại vì API hoặc hành vi chưa được triển khai.
3. **Green:** triển khai thao tác chuyển tiền tối thiểu trong một transaction.
4. **Thêm test từ chối:** số tiền không hợp lệ, thiếu số dư, tài khoản không tồn tại; xác nhận dữ liệu không đổi.
5. **Thêm test rollback:** buộc một thao tác ghi sau đó thất bại và xác nhận mọi thay đổi trước đó đã được hoàn tác.
6. **Thêm test consistency:** xác nhận tổng số dư, constraint và lịch sử giao dịch phản ánh cùng một kết quả.
7. **Thêm test đồng thời/idempotency:** kiểm tra yêu cầu cạnh tranh hoặc gửi lại nếu thuộc hợp đồng.
8. **Refactor:** làm rõ transaction boundary, tách policy và repository khi cần; giữ các kiểm thử liên quan xanh.
9. **Chạy integration suite trong CI:** xác nhận hành vi trên database và cấu hình gần với môi trường triển khai.

Trong bước Red, test rollback phải có thể chạy và quan sát dữ liệu thật của test database. Một mock ném exception có thể kiểm tra cách service phản ứng, nhưng không chứng minh database đã rollback. Hãy dùng integration test cho điều đó.

## 15. Checklist đánh giá giao dịch và rollback

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Ranh giới transaction có bao trọn các thao tác phải cùng thành công không? | Các lần ghi liên quan cùng commit hoặc rollback |
| Luồng thành công đã được xác nhận chưa? | Đọc lại trạng thái sau khi service hoàn tất thấy dữ liệu đúng |
| Lỗi giữa chừng có rollback không? | Các thay đổi trước điểm lỗi không còn sau transaction |
| Test có đo đúng ranh giới commit/rollback không? | Không bị transaction ngoài của test che khuất |
| Bất biến có được kiểm tra không? | Số dư, constraint, lịch sử và liên kết dữ liệu nhất quán |
| Cạnh tranh đồng thời có được bảo vệ không? | Lock/version/isolation ngăn cập nhật mất hoặc chi tiêu vượt |
| Yêu cầu lặp có an toàn không? | Idempotency hoặc uniqueness ngăn tạo giao dịch trùng |
| Tác động bên ngoài có được xử lý riêng không? | Outbox, retry hoặc compensation có hợp đồng rõ |
| Fixture có cô lập không? | Database/schema riêng, ID riêng và cleanup đúng phạm vi |

TDD cho transaction không dừng ở việc kiểm tra một ngoại lệ được ném ra. Cần chứng minh trạng thái dữ liệu sau khi transaction kết thúc: thành công thì tất cả thay đổi hợp lệ cùng tồn tại; thất bại thì không còn thay đổi dở dang; và các bất biến vẫn đúng. Khi test được viết ở đúng ranh giới, nhóm có thể thay đổi repository, transaction manager hoặc cách triển khai mà vẫn bảo vệ hành vi nghiệp vụ đã thống nhất.
