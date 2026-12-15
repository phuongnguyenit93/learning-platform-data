# Đọc báo cáo thất bại và rút ngắn thời gian chạy vòng phản hồi

Trong Test-Driven Development (TDD), chất lượng của vòng phản hồi quyết định mức độ hữu ích của chu trình **Red–Green–Refactor**. Sau khi viết một kiểm thử, lập trình viên cần biết nhanh kiểm thử thất bại ở đâu, vì sao thất bại và thay đổi nhỏ nào có thể làm nó đạt. Một báo cáo thất bại rõ ràng giúp tìm đúng nguyên nhân; một quy trình chạy kiểm thử gọn giúp nhận được thông tin đó khi thay đổi vẫn còn nhỏ.

Đọc báo cáo kiểm thử không chỉ là tìm dòng chữ `FAILED`. Cần phân biệt lỗi biên dịch, lỗi khởi tạo kiểm thử, assertion không đúng, ngoại lệ ngoài dự kiến, timeout và lỗi môi trường. Mỗi loại cần cách điều tra khác nhau. Sau khi sửa, hãy chạy lại kiểm thử mục tiêu, rồi mở rộng đến các kiểm thử liên quan để xác nhận không tạo hồi quy.

## Vòng phản hồi trong TDD

Một vòng phản hồi thực tế gồm các bước sau:

```mermaid
flowchart TD
    A[Viết một kiểm thử nhỏ] --> B[Chạy kiểm thử]
    B --> C{Kết quả?}
    C -->|Thất bại đúng dự kiến| D[Đọc báo cáo và xác nhận nguyên nhân]
    C -->|Lỗi thiết lập hoặc biên dịch| E[Sửa môi trường hoặc bộ kiểm thử]
    D --> F[Viết mã tối thiểu để đạt]
    E --> B
    F --> G[Chạy lại kiểm thử mục tiêu]
    G --> H{Đạt?}
    H -->|Chưa| D
    H -->|Rồi| I[Refactor và chạy lại]
    I --> J[Chạy nhóm kiểm thử liên quan]
    J --> A
```

Ở bước **Red**, kiểm thử mới nên thất bại vì hành vi mong muốn chưa có hoặc đang sai. Nếu lệnh chạy dừng ở lỗi biên dịch, không tìm thấy kiểm thử hay không tạo được kết nối thử nghiệm, ta chưa xác nhận được hành vi bằng một assertion thất bại. Ở bước **Green**, tập trung làm kiểm thử mục tiêu đạt với thay đổi nhỏ. Ở bước **Refactor**, chạy lại kiểm thử để chắc chắn hành vi quan sát được vẫn giữ nguyên.

Thời gian phản hồi là khoảng thời gian từ lúc bắt đầu một thay đổi đến khi nhận được thông tin đủ tin cậy để quyết định bước tiếp theo. Nếu mỗi chỉnh sửa nhỏ đều phải chờ cả bộ kiểm thử đầu cuối rất lâu, lập trình viên có xu hướng gom nhiều thay đổi trước khi kiểm tra. Khi đó, nếu có lỗi, phạm vi cần điều tra lớn hơn và khó xác định thay đổi gây lỗi. Một bộ kiểm thử đơn vị nhanh, đáng tin cậy giúp duy trì các vòng lặp nhỏ.

## Đọc cấu trúc của một báo cáo thất bại

Một báo cáo từ JUnit hoặc công cụ build thường cung cấp các thông tin quan trọng sau:

| Thông tin | Cần tìm gì | Ý nghĩa |
|---|---|---|
| Test suite và tên kiểm thử | Lớp, phương thức hoặc tên hiển thị (`@DisplayName`). | Xác định chính xác tình huống đang thất bại. |
| Trạng thái | Failed, Error, Skipped hoặc Aborted. | Phân biệt assertion sai với ngoại lệ, bỏ qua hoặc hủy kiểm thử. |
| Thông báo | Expected/actual, thông điệp assertion hoặc ngoại lệ. | Cho biết điều kiện nào không thỏa hoặc thao tác nào phát sinh lỗi. |
| Stack trace | Tên lớp, phương thức và số dòng. | Lần theo đường đi dẫn đến lỗi. |
| Cause chain | Các phần `Caused by` và ngoại lệ lồng nhau. | Tìm nguyên nhân gốc phía sau một ngoại lệ bao ngoài. |
| Thời lượng | Thời gian của từng kiểm thử và toàn bộ task. | Phát hiện kiểm thử chậm hoặc thời gian tăng bất thường. |
| Môi trường | JDK, phiên bản thư viện, cấu hình, biến môi trường và dữ liệu. | So sánh kết quả giữa máy cá nhân và CI. |

### Phân biệt Failed, Error, Skipped và lỗi build

- **Failed:** kiểm thử đã chạy đến một phép kiểm tra nhưng kết quả không thỏa điều kiện mong đợi, thường là một assertion thất bại. Đây thường là tín hiệu trực tiếp nhất để kiểm tra hành vi sản phẩm hoặc oracle của kiểm thử.
- **Error:** kiểm thử không hoàn tất bình thường do ngoại lệ ngoài dự kiến, lỗi trong phần chuẩn bị dữ liệu, lỗi extension hoặc lỗi hạ tầng. Hãy đọc loại ngoại lệ và chuỗi nguyên nhân trước khi sửa mã nghiệp vụ.
- **Skipped/Disabled:** kiểm thử không được thực thi, ví dụ bị đánh dấu `@Disabled` hoặc bị điều kiện chạy loại bỏ. Trạng thái này không chứng minh hành vi đang đúng.
- **Aborted:** kiểm thử bị hủy có chủ đích hoặc do điều kiện môi trường, chẳng hạn assumption không thỏa. Cần xem lý do hủy để biết trường hợp đó có được kỳ vọng hay không.
- **Lỗi biên dịch hoặc discovery:** task biên dịch thất bại, JUnit không tìm thấy test engine hoặc không phát hiện phương thức kiểm thử. Khi đó chưa có kết quả kiểm thử để đánh giá hành vi.

Tên trạng thái hiển thị có thể khác nhau giữa IDE, JUnit và công cụ build. Hãy đọc thông báo chi tiết cùng log của task, không kết luận chỉ từ màu đỏ hoặc tổng số test thất bại.

## Đọc một assertion thất bại

Giả sử kiểm thử miễn phí giao hàng tại ngưỡng 500.000 đồng báo cáo:

```text
ShippingFeeCalculatorTest > waivesFeeAtFreeShippingThreshold FAILED
org.opentest4j.AssertionFailedError:
expected: <0> but was: <30000>
    at ShippingFeeCalculatorTest.waivesFeeAtFreeShippingThreshold(
        ShippingFeeCalculatorTest.java:24)
```

Đọc báo cáo theo thứ tự:

1. Xác định kiểm thử `waivesFeeAtFreeShippingThreshold` trong lớp `ShippingFeeCalculatorTest` là tình huống thất bại.
2. `expected: <0>` là giá trị kiểm thử mong đợi; `was: <30000>` là giá trị thực tế được trả về.
3. Dòng `ShippingFeeCalculatorTest.java:24` chỉ đến assertion cần xem trước. Mở kiểm thử để xác nhận đầu vào thực sự là `500_000` và kết quả mong đợi được lấy từ quy tắc nghiệp vụ đã thống nhất.
4. Lần theo lời gọi đến `ShippingFeeCalculator.calculate`. Nếu điều kiện trong mã dùng `subtotal > 500_000`, giá trị đúng bằng ngưỡng vẫn bị tính phí. Quy tắc yêu cầu “từ 500.000 đồng trở lên” nên điều kiện cần bao gồm giá trị bằng ngưỡng.
5. Sửa điều kiện, chạy lại kiểm thử mục tiêu và sau đó chạy các kiểm thử quanh ngưỡng.

Điểm quan trọng là kiểm tra cả hai phía của phép so sánh. Nếu expected được viết sai hoặc không còn khớp với yêu cầu, sửa mã sản phẩm để chạy xanh sẽ làm hệ thống tuân theo quy tắc sai. Nếu expected đúng, actual giúp khoanh vùng hành vi cần sửa.

Với `assertEquals`, JUnit nhận giá trị mong đợi trước và giá trị thực tế sau:

```java
@Test
void waivesFeeAtFreeShippingThreshold() {
    int subtotal = 500_000;

    assertEquals(
            0,
            calculator.calculate(subtotal),
            "Đơn hàng đạt ngưỡng phải được miễn phí giao hàng"
    );
}
```

Thông điệp assertion nên giải thích quy tắc hoặc bối cảnh nghiệp vụ. Không cần lặp lại tên phương thức hoặc viết thông điệp dài nếu expected, actual và tên kiểm thử đã đủ rõ.

## Đọc stack trace và tìm nguyên nhân gốc

Stack trace liệt kê các lời gọi tại thời điểm ngoại lệ xảy ra. Khi đọc, hãy tìm frame đầu tiên thuộc mã ứng dụng hoặc mã kiểm thử có liên quan, rồi lần theo các lời gọi xung quanh. Những frame của JUnit, reflection hoặc Gradle thường là hạ tầng thực thi; chúng cho biết kiểm thử được gọi qua đâu nhưng hiếm khi là nơi cần sửa đầu tiên.

Ví dụ:

```text
java.lang.IllegalStateException: Cannot create order
    at com.example.OrderService.place(OrderService.java:42)
    at com.example.OrderServiceTest.rejectsUnavailableStock(OrderServiceTest.java:31)
Caused by: java.net.ConnectException: Connection refused
    at com.example.StockHttpClient.getStock(StockHttpClient.java:67)
```

Ngoại lệ bao ngoài là `IllegalStateException`, nhưng nguyên nhân sâu hơn là `ConnectException` khi gọi dịch vụ tồn kho. Nếu đây là kiểm thử đơn vị của quyết định trong `OrderService`, việc gọi HTTP thật cho thấy phụ thuộc chưa được kiểm soát. Có thể truyền một `StockGateway` vào dịch vụ và dùng stub hoặc fake trong kiểm thử. Nếu đây là kiểm thử tích hợp có mục tiêu xác nhận kết nối thật, hãy kiểm tra dịch vụ thử nghiệm, địa chỉ, cổng, thông tin xác thực và trạng thái khởi động.

Khi có nhiều phần `Caused by`, đọc từ ngoại lệ được báo ra đến nguyên nhân sâu nhất, nhưng đừng mặc định nguyên nhân sâu nhất luôn là lỗi cần sửa. Ví dụ, `FileNotFoundException` có thể là hậu quả của một đường dẫn cấu hình sai; nguyên nhân gốc về mặt hệ thống là cấu hình môi trường. Kết hợp stack trace với dữ liệu đầu vào, log và cách thiết lập kiểm thử.

## Phân loại lỗi trước khi sửa

| Nhóm lỗi | Dấu hiệu thường gặp | Hướng điều tra |
|---|---|---|
| Biên dịch mã sản phẩm | `Compilation failed`, lỗi kiểu hoặc symbol không tồn tại. | Kiểm tra chữ ký hàm, import, kiểu dữ liệu và thay đổi gần nhất. |
| Biên dịch mã kiểm thử | Lỗi trong `src/test`, thiếu dependency hoặc API test không đúng phiên bản. | Kiểm tra import JUnit, cấu hình test dependency và chữ ký assertion. |
| Không phát hiện kiểm thử | Không có test chạy, engine không được nạp hoặc tên lớp không khớp. | Kiểm tra `@Test`, test engine, quy ước tên và cấu hình runner. |
| Chuẩn bị hoặc teardown | Lỗi trong `@BeforeEach`, `@BeforeAll`, `@AfterEach` hoặc extension. | Kiểm tra fixture, dữ liệu, tài nguyên và thứ tự khởi tạo/đóng. |
| Assertion thất bại | Expected khác actual hoặc điều kiện boolean sai. | Xác nhận oracle, đầu vào, nhánh nghiệp vụ và trạng thái trước khi assertion. |
| Ngoại lệ ngoài dự kiến | `NullPointerException`, `IllegalStateException` hoặc ngoại lệ I/O. | Xem frame đầu tiên thuộc mã liên quan và chuỗi `Caused by`. |
| Timeout hoặc treo | Kiểm thử vượt giới hạn thời gian, chờ khóa hoặc chờ I/O. | Kiểm tra vòng lặp, deadlock, sleep, timeout mạng và tài nguyên dùng chung. |
| Flaky test | Cùng mã và dữ liệu nhưng lúc đạt lúc thất bại. | Tìm phụ thuộc thời gian, ngẫu nhiên, thứ tự chạy, luồng song song hoặc trạng thái dùng chung. |
| Môi trường/tích hợp | Chỉ lỗi trên CI hoặc khi gọi dịch vụ thật. | So sánh JDK, cấu hình, biến môi trường, quyền truy cập, dữ liệu và phiên bản dịch vụ. |

Không nên thay đổi nhiều thành phần cùng lúc khi chưa xác định nhóm lỗi. Một thay đổi nhỏ có mục tiêu giúp lần chạy kế tiếp cung cấp thông tin rõ hơn.

## Quy trình điều tra một lần chạy thất bại

1. **Ghi lại tình huống cụ thể.** Lưu tên lớp và phương thức kiểm thử, đầu vào, thông báo, stack trace, thời điểm chạy và môi trường liên quan.
2. **Chạy riêng kiểm thử thất bại.** Dùng bộ lọc của công cụ build hoặc IDE để loại bớt nhiễu. Xác nhận lỗi có tái hiện khi chạy độc lập hay không.
3. **Đọc assertion và frame liên quan.** So sánh expected với actual; tìm dòng mã ứng dụng hoặc mã kiểm thử đầu tiên có ý nghĩa; đọc thêm cause chain nếu là ngoại lệ.
4. **Xác minh oracle và dữ liệu.** Đối chiếu expected với yêu cầu hoặc ví dụ đã được xác nhận. Kiểm tra dữ liệu có đúng miền, đúng đơn vị và đúng điều kiện tiền đề không.
5. **Phân biệt lỗi sản phẩm, lỗi kiểm thử và lỗi môi trường.** Nếu kiểm thử dùng sai dữ liệu hoặc phụ thuộc chưa được khởi tạo, sửa phần kiểm thử. Nếu mã vi phạm quy tắc đã xác nhận, sửa mã sản phẩm. Nếu phụ thuộc ngoài không sẵn sàng, xử lý cấu hình hoặc môi trường kiểm thử.
6. **Tạo thay đổi nhỏ nhất có thể.** Tránh sửa đồng thời assertion, fixture và mã sản phẩm khi chưa có lý do. Thay đổi nhỏ giúp xác định liệu giả thuyết điều tra có đúng.
7. **Chạy lại theo phạm vi tăng dần.** Chạy phương thức hoặc lớp trước, sau đó nhóm kiểm thử đơn vị liên quan, rồi kiểm thử tích hợp hoặc toàn bộ task theo phạm vi ảnh hưởng.
8. **Ghi nhận kết quả và nguyên nhân.** Nếu lỗi có thể tái diễn, bổ sung kiểm thử hồi quy thể hiện điều kiện đã gây lỗi. Không chỉ ghi “đã sửa”; hãy nêu quy tắc được bảo vệ.

Nếu kiểm thử chỉ thất bại khi chạy cùng các kiểm thử khác, hãy kiểm tra trạng thái dùng chung như biến `static`, singleton có thể thay đổi, thư mục dùng chung, cổng mạng cố định hoặc dữ liệu cơ sở dữ liệu không được dọn dẹp. Một kiểm thử đơn lẻ đạt không chứng minh nó độc lập với thứ tự chạy.

## Chạy kiểm thử mục tiêu để nhận phản hồi nhanh

Trong quá trình TDD, chạy kiểm thử nhỏ nhất có thể trả lời câu hỏi hiện tại. Sau khi kiểm thử mục tiêu đạt, mở rộng phạm vi để phát hiện tương tác và hồi quy.

### Gradle và JUnit 5

Với Gradle Wrapper trên Windows PowerShell, có thể chạy một lớp kiểm thử:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest"
```

Hoặc lọc đến một phương thức:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest.waivesFeeAtFreeShippingThreshold"
```

Khi cần thêm log của task:

```powershell
.\gradlew.bat test --tests "com.example.ShippingFeeCalculatorTest" --info
```

Gradle thường tạo báo cáo HTML tại `build/reports/tests/test/index.html` và kết quả XML tại `build/test-results/test/`. Báo cáo HTML thuận tiện để xem lớp, phương thức, thời lượng và stack trace; XML hữu ích cho CI hoặc công cụ tổng hợp kết quả. Đường dẫn có thể thay đổi nếu dự án cấu hình lại `Test` task hoặc thư mục build.

### Maven và JUnit 5

Với Maven Wrapper, có thể chạy một lớp hoặc phương thức bằng Surefire:

```powershell
.\mvnw.cmd -Dtest=ShippingFeeCalculatorTest test
```

```powershell
.\mvnw.cmd "-Dtest=ShippingFeeCalculatorTest#waivesFeeAtFreeShippingThreshold" test
```

Báo cáo Surefire thường nằm trong `target/surefire-reports/`. Nếu dự án dùng cấu hình plugin hoặc module khác nhau, hãy xem task/test goal tương ứng trong cấu hình build để xác định đúng lệnh và nơi lưu báo cáo.

Tên package và lớp trong lệnh là ví dụ; thay bằng tên thực tế của dự án. Bộ lọc giúp giảm thời gian chạy và làm log tập trung vào tình huống đang điều tra. Sau khi sửa xong, luôn chạy lại các kiểm thử liên quan và bộ kiểm thử rộng hơn phù hợp với thay đổi.

## Những cách rút ngắn thời gian phản hồi

### Chọn đúng cấp kiểm thử

Kiểm thử đơn vị nên kiểm tra quy tắc của một thành phần với phụ thuộc được kiểm soát. Không cần khởi động ứng dụng đầy đủ hoặc gọi dịch vụ Internet để xác nhận một phép tính đơn giản. Dùng stub hoặc fake cho phụ thuộc bên ngoài trong kiểm thử đơn vị; dành kiểm thử tích hợp cho việc xác nhận adapter, truy vấn, cấu hình và hợp đồng giữa các thành phần.

Một cấu trúc kiểm thử hợp lý thường có nhiều kiểm thử đơn vị nhanh, số lượng vừa phải kiểm thử tích hợp và một nhóm nhỏ kiểm thử đầu cuối cho các luồng nghiệp vụ quan trọng. Đây là định hướng tổ chức, không phải tỷ lệ cố định cho mọi dự án.

### Giảm công việc chuẩn bị không cần thiết

- Tạo fixture tối thiểu, chỉ chứa dữ liệu cần cho tình huống đang kiểm tra.
- Tránh khởi tạo lại toàn bộ ngữ cảnh ứng dụng nếu kiểm thử chỉ cần một lớp nghiệp vụ.
- Dùng dữ liệu trong bộ nhớ cho kiểm thử đơn vị khi mục tiêu không phải xác nhận cơ sở dữ liệu.
- Chỉ tạo tệp, container hoặc tài nguyên ngoài khi hành vi cần kiểm tra thực sự phụ thuộc vào chúng.
- Dọn dẹp tài nguyên sau kiểm thử để lần chạy sau bắt đầu từ trạng thái xác định.

Không nên chia sẻ một fixture có trạng thái thay đổi giữa nhiều kiểm thử chỉ để tiết kiệm thời gian khởi tạo. Lợi ích nhỏ có thể đổi lấy lỗi phụ thuộc thứ tự và khó tái hiện. Chia sẻ dữ liệu bất biến hoặc dữ liệu thiết lập an toàn khi có thể chứng minh các kiểm thử độc lập.

### Loại bỏ nguyên nhân làm kiểm thử chậm hoặc thất thường

`Thread.sleep` thường khiến kiểm thử vừa chậm vừa không ổn định vì thời gian chờ không bảo đảm sự kiện đã xảy ra. Với xử lý bất đồng bộ, hãy chờ một điều kiện có giới hạn thời gian hoặc dùng công cụ đồng bộ phù hợp. Với logic phụ thuộc ngày giờ, truyền `Clock` có thể điều khiển thay vì đọc đồng hồ hệ thống trực tiếp. Với dữ liệu ngẫu nhiên, cố định seed khi cần tái lập và ghi seed vào thông báo khi kiểm thử phát hiện lỗi.

Tránh gọi mạng thật trong kiểm thử đơn vị. Với kiểm thử tích hợp, dùng dịch vụ thử nghiệm có cấu hình rõ, timeout hợp lý và dữ liệu riêng cho mỗi lần chạy. Nếu dịch vụ ngoài có thể gián đoạn, báo cáo phải phân biệt lỗi phụ thuộc ngoài với lỗi quy tắc nghiệp vụ.

### Chạy song song có kiểm soát

Chạy song song có thể giảm tổng thời gian, nhưng chỉ an toàn khi kiểm thử độc lập về trạng thái và tài nguyên. Trước khi bật song song, kiểm tra các kiểm thử có dùng chung tên tệp, cổng, bản ghi cơ sở dữ liệu, biến toàn cục hoặc tài khoản thử nghiệm hay không. Dùng tài nguyên riêng cho từng kiểm thử hoặc đồng bộ hóa ở đúng ranh giới cần thiết.

Nếu chạy tuần tự thì đạt nhưng chạy song song thất bại, đó là dấu hiệu cần điều tra tranh chấp tài nguyên hoặc trạng thái dùng chung. Không nên tắt chạy song song như cách che giấu lỗi nếu cấu hình CI vẫn thực thi song song.

### Tận dụng chạy tăng dần và bộ lọc

Trong lúc phát triển, dùng bộ lọc lớp/phương thức để kiểm tra nhanh. Sau đó để công cụ build tận dụng biên dịch tăng dần và cache khi đầu vào chưa đổi. Khi nghi ngờ kết quả bị bỏ qua do trạng thái build hoặc cần xác minh một lần chạy mới hoàn toàn, có thể yêu cầu chạy lại task theo tùy chọn của công cụ; cần hiểu tác động thời gian trước khi áp dụng cho toàn dự án.

Không nên dùng lệnh chạy toàn bộ build sạch sau mỗi chỉnh sửa nhỏ nếu câu hỏi hiện tại chỉ liên quan đến một hàm. Ngược lại, không dừng ở kiểm thử mục tiêu khi thay đổi đã ảnh hưởng đến nhiều lớp hoặc ranh giới tích hợp.

### Tách bộ kiểm thử nhanh và chậm

Có thể phân nhóm kiểm thử bằng source set, task, tag hoặc cấu hình của build tool. Ví dụ, nhóm có thể chạy kiểm thử đơn vị ở mỗi vòng phát triển và pull request, còn kiểm thử tích hợp hoặc đầu cuối chạy ở giai đoạn CI phù hợp. Việc tách nhóm cần được ghi rõ trong quy trình để kiểm thử quan trọng không bị bỏ quên.

Đừng đánh dấu một kiểm thử là chậm hoặc loại nó khỏi CI chỉ vì nó thường thất bại. Trước hết xác định nó đang kiểm tra điều gì, liệu có thể giảm thời gian chuẩn bị hay làm cho phụ thuộc ổn định hơn không.

## Khi kiểm thử chỉ lỗi trên CI

Nếu máy cá nhân đạt nhưng CI thất bại, hãy so sánh những khác biệt có thể ảnh hưởng kết quả:

- Phiên bản JDK, hệ điều hành, locale và múi giờ.
- Phiên bản dependency, plugin build và cấu hình test engine.
- Biến môi trường, secret, quyền truy cập và endpoint dịch vụ thử nghiệm.
- Thứ tự hoặc mức song song của kiểm thử.
- Tệp, thư mục tạm, cổng mạng và dữ liệu dùng chung.
- Tài nguyên CPU/bộ nhớ và giới hạn thời gian của runner.

Đọc artifact báo cáo của đúng lần chạy CI, gồm XML, log và stack trace. Nếu có thể tái hiện bằng cùng phiên bản JDK và cấu hình, chạy riêng kiểm thử thất bại trước. Nếu chỉ xuất hiện dưới tải hoặc khi chạy song song, giữ lại thông tin về mức song song và tài nguyên để điều tra. Không sửa expected hoặc tăng timeout hàng loạt chỉ để làm CI xanh mà chưa xác định nguyên nhân.

## Dùng JUnit để làm báo cáo dễ đọc hơn

Tên kiểm thử nên mô tả điều kiện và kết quả. `@DisplayName` có thể cung cấp câu mô tả dễ đọc trong báo cáo, trong khi tên phương thức vẫn giữ quy ước đặt tên của dự án:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    @DisplayName("Miễn phí giao hàng khi tổng tiền đạt ngưỡng")
    void waivesFeeAtFreeShippingThreshold() {
        assertEquals(
                0,
                new ShippingFeeCalculator().calculate(500_000),
                "Đơn hàng đạt ngưỡng phải được miễn phí giao hàng"
        );
    }
}
```

Với nhiều điều kiện độc lập trong cùng một tình huống, `assertAll` giúp hiển thị nhiều assertion thất bại trong một lần chạy:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void calculatesOrderSummary() {
    OrderSummary summary = service.summarize(sampleOrder());

    assertAll(
            () -> assertEquals(3, summary.itemCount()),
            () -> assertEquals(150_000, summary.subtotal()),
            () -> assertEquals(0, summary.shippingFee())
    );
}
```

Chỉ nhóm assertion khi chúng cùng mô tả một kết quả tổng thể và có thể đánh giá độc lập. Nếu một assertion phụ thuộc vào điều kiện tiên quyết của assertion trước, tách thành kiểm thử hoặc bước kiểm tra riêng để tránh tiếp tục trên dữ liệu không hợp lệ.

## Những cách xử lý làm vòng phản hồi kém tin cậy

- **Chỉ sửa expected để kiểm thử đạt:** trước hết đối chiếu với yêu cầu hoặc oracle đã xác nhận. Expected thay đổi khi hợp đồng thay đổi, không phải chỉ vì actual khác.
- **Thêm `sleep` hoặc tăng timeout tùy tiện:** tìm nguyên nhân đồng bộ, deadlock, tải hoặc phụ thuộc ngoài; đặt timeout theo hợp đồng thực tế.
- **Chạy lại liên tục cho đến khi xanh:** nếu một lần chạy đạt và một lần chạy thất bại với cùng điều kiện, cần điều tra flaky test. Retry có thể che khuất lỗi và làm báo cáo CI khó hiểu.
- **Chạy toàn bộ suite cho mọi chỉnh sửa:** dùng bộ lọc trong vòng lặp ngắn, nhưng vẫn chạy nhóm liên quan và kiểm thử rộng hơn trước khi hoàn tất thay đổi.
- **Mock tất cả các lời gọi:** kiểm thử có thể chỉ xác nhận chi tiết tương tác và bỏ qua hành vi thật. Giữ kiểm thử tích hợp ở các ranh giới cần xác minh.
- **Bỏ qua kiểm thử lỗi vì khó tái hiện:** lưu log, dữ liệu, seed, phiên bản và điều kiện chạy; tạo kiểm thử hồi quy khi đã xác định được nguyên nhân.
- **Sửa nhiều lớp cùng lúc:** thay đổi nhỏ theo giả thuyết cụ thể giúp đọc kết quả lần chạy kế tiếp dễ hơn.

## Checklist trước khi kết thúc một vòng TDD

- [ ] Tôi biết chính xác lớp và phương thức kiểm thử nào đã chạy.
- [ ] Tôi đã đọc trạng thái, thông báo assertion hoặc ngoại lệ và stack trace liên quan.
- [ ] Tôi đã xác minh expected dựa trên yêu cầu, ví dụ được duyệt hoặc oracle phù hợp.
- [ ] Tôi phân biệt được lỗi sản phẩm, lỗi kiểm thử và lỗi môi trường.
- [ ] Tôi đã chạy lại kiểm thử mục tiêu sau thay đổi.
- [ ] Tôi đã chạy các kiểm thử liên quan sau khi kiểm thử mục tiêu đạt.
- [ ] Tôi đã chạy kiểm thử tích hợp hoặc bộ kiểm thử rộng hơn khi phạm vi thay đổi yêu cầu.
- [ ] Nếu lỗi thất thường, tôi đã lưu thông tin để tái hiện và điều tra thay vì chỉ retry.

Đọc báo cáo tốt giúp biến một lần chạy thất bại thành thông tin hành động được: kiểm thử nào sai, sai ở điều kiện nào, nguyên nhân nằm ở đâu và bước tiếp theo cần kiểm chứng điều gì. Kết hợp việc chạy kiểm thử theo phạm vi tăng dần, kiểm soát phụ thuộc và giữ kiểm thử đơn vị nhanh, nhóm có thể duy trì vòng phản hồi ngắn trong Red–Green–Refactor và thay đổi mã an toàn hơn.
