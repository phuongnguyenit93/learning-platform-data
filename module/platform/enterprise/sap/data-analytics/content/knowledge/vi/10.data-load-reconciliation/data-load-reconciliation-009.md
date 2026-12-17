# Thử nạp bù một phạm vi và kiểm tra kết quả sau chạy lại

> **Trọng tâm:** Nạp bù có giới hạn phải khôi phục đúng dòng thiếu và giữ nguyên những dòng đang đúng, không chỉ đưa tác vụ về trạng thái xanh. **Nguyên tắc cốt lõi:** Chỉ đề nghị công bố khi đối soát từng khóa, từng công ty và thử chạy lại đều đạt; cùng một dữ liệu được tiếp nhận lại không được trở thành doanh thu mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Khoanh phạm vi nạp bù bằng khóa và mốc kiểm soát, thay vì chạy lại cả kỳ theo cảm tính.
- Phân biệt khôi phục luồng trích xuất với khôi phục những dòng đã bị quy tắc biến đổi loại sai.
- Dự đoán số dòng và số tiền sau từng bước, kể cả khi một bước thành công nhưng toàn phạm vi chưa đủ.
- Thử chạy lại cùng dữ liệu để chứng minh tính lặp an toàn: nhiều lần tiếp nhận không tạo nhiều dòng hiện hành cho cùng khóa.
- Lập biên bản đủ để nghiệp vụ, phát triển, phân tích và vận hành cùng quyết định giữ chặn hay công bố lại.

## 1. Bối cảnh và giới hạn bài thực hành

Trong chương **Đối soát lượt nạp** của SAP Data Analytics, bài này tập trung vào một quyết định vận hành: có thể cho công bố lại số liệu sau một lần nạp bù có giới hạn hay chưa. Người học cần tạo được bằng chứng ở cả lớp dòng chứng từ, số tổng theo công ty và đường tiêu thụ báo cáo.

Bài dùng **dữ liệu giả lập DT-06**, không phải dữ liệu khách hàng hay bằng chứng đã chạy trên một tenant SAP. Các bảng kết quả dưới đây là đáp án tính từ bộ mẫu. Khi áp dụng vào SAP Datasphere, BW/4HANA hoặc sản phẩm dữ liệu được tiêu thụ qua SAP Analytics Cloud, phải thay tên minh họa bằng đối tượng, quyền và cơ chế khôi phục được hệ thống thực hỗ trợ. Bài không cung cấp lệnh sửa dữ liệu sản xuất.

## 2. Bộ dữ liệu kiểm soát DT-06

### 2.1. Những điều không được thay đổi trong lúc thử

Phạm vi là kỳ **06/2026**, sổ **0L**, hệ thống **S1**, múi giờ Việt Nam; số tiền trình bày theo **triệu đồng**, cùng loại tiền **VND**. Tất cả dòng đã ghi sổ; không có thuế hay chuyển đổi tỷ giá. Công thức là tổng giá trị **có dấu** của các dòng doanh thu theo ngày hạch toán. Dấu âm của bản đảo đã nằm trong số tiền: không đảo dấu thêm lần nữa và không loại riêng hóa đơn gốc khi đã cộng cả dòng gốc lẫn dòng đảo.

Khóa dòng đầy đủ gồm `(hệ thống, mã công ty, năm tài chính, số chứng từ, dòng)`. Sổ 0L là bộ lọc cố định của bộ mẫu này. Nếu triển khai có nhiều sổ hoặc nhiều bản ghi cho một dòng, phải xác nhận lại hạt dữ liệu và khóa thực trước khi dùng cách gộp; không mặc định khóa mẫu đủ cho mọi CDS hay mọi InfoProvider.

| Nhãn dùng trong bài | Khóa đầy đủ | Giờ ghi sổ ngày 30/06/2026 | Nội dung | Giá trị | Lượt dự kiến |
|---|---|---|---|---:|---|
| K1 | S1 / A / 2026 / 61001 / 10 | 16:20 | INV-A | +120 | L1 |
| K2 | S1 / A / 2026 / 61002 / 10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | S1 / B / 2026 / 62001 / 10 | 17:40 | INV-B | +75 | L3 |
| K4 | S1 / B / 2026 / 62002 / 10 | 17:50 | INV-B2 | +45 | L3 |

Mốc đối chiếu là **18:00 ngày 30/06/2026**. Đặt tên bản kiểm soát là **C18** để tránh nhầm với thời điểm tác vụ nạp bù thực sự chạy. L1 chốt đến hết 17:00; L2 đọc sau 17:00 đến hết 17:30 nhưng loại nhầm dòng âm; L3 đọc sau 17:30 đến hết 18:00 nhưng bị bỏ qua khi tác vụ dừng. Trước sửa, đích chỉ có K1.

Các khoảng giờ này mô tả nhật ký thử, **không phải định nghĩa delta của SAP**. Không tự lấy giờ ghi sổ làm con trỏ thay cho giao thức nguồn. Một thay đổi được ghi nhận muộn có thể không nằm trong bộ lọc giờ tự đặt, dù thuộc kỳ đang sửa.

### 2.2. Vì sao tổng hiện tại không đủ để quyết định

| Phạm vi | Dòng nguồn C18 | Giá trị nguồn | Dòng đích trước sửa | Giá trị đích | Đích trừ nguồn |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 1 | 120 | +120 |
| B | 2 | 120 | 0 | 0 | −120 |
| Tổng | 4 | 120 | 1 | 120 | 0 |

Tổng ròng 120 ở hai phía bằng nhau vì hai sai lệch theo công ty triệt tiêu nhau. Đích thiếu ba khóa, không phải đã đủ dữ liệu. Với B trước sửa, số 0 trong bảng đối soát là quy ước trình bày cho tập rỗng; không được biến nó thành bằng chứng có hai dòng giá trị bù trừ. Với A sau sửa, số 0 thực sự hình thành từ hai dòng +120 và −120.

Phạm vi **nạp bù** đúng là K2, K3, K4. Phạm vi **kiểm chứng cuối** là cả K1–K4, vì phải bảo vệ K1 đang đúng. Phạm vi **thử chạy lại** cũng phải được ghi rõ: bài dùng chạy lại cùng tập sửa K2–K4 sau khi đã hoàn tất; có thể bổ sung một phép đọc lại toàn bộ K1–K4 nếu cơ chế được hỗ trợ. Hai phép thử không được nhập nhằng trong nhật ký.

## 3. Chốt hợp đồng chạy bù trước khi bấm chạy

### 3.1. Phiếu phạm vi tối thiểu

| Trường phải ghi | Giá trị hoặc yêu cầu của DT-06 | Lý do |
|---|---|---|
| Mã ca và bản kiểm soát | DT-06, C18 | Mọi lần so sánh cùng một chuẩn |
| Miền dữ liệu | S1, kỳ 06/2026, sổ 0L, A và B | Không kéo nhầm công ty hoặc sổ khác |
| Mốc nguồn | 18:00 ngày 30/06/2026, múi giờ Việt Nam | Tách độ mới dữ liệu khỏi giờ kết thúc job |
| Khóa và hạt | Năm thành phần như mục 2.1; một dòng hiện hành mỗi khóa | Tránh gộp chứng từ khác hoặc nhân dòng |
| Tập cần khôi phục | K2, K3, K4; K1 phải giữ nguyên | Sửa thiếu, không viết lại dữ liệu đúng tùy tiện |
| Quy tắc sai và bản sửa | Bản cũ loại dấu âm; bản mới giữ giá trị có dấu | Chứng minh đã sửa nguyên nhân chứ không chỉ nhập số |
| Nguồn thực | Tên kết nối, đối tượng CDS/nguồn được phép, phiên bản, giao thức | Xác định hỗ trợ full/delta, khóa và quyền |
| Cơ chế phục hồi | Ghi lựa chọn, điều kiện áp dụng, người phụ trách | Không coi mọi nút Run/Resume/Restart tương đương |
| Trạng thái công bố | Chặn nhánh đang lỗi đến khi đủ toàn phạm vi | Không cho người xem hiểu số tạm là số đã duyệt |
| Dấu vết | Mã run/request, số đọc, loại, ghi mới, cập nhật, bỏ qua, lỗi | Số đọc nguồn không đồng nghĩa số dòng thực nạp |
| Kiểm soát song song | Cách ngăn lịch kế tiếp ghi chồng hoặc cách tách thế hệ dữ liệu | Không so hai lần trên đích đang đổi |
| Điều kiện dừng | Khóa ngoài phạm vi, thiếu bằng chứng, trùng khóa, sai số, sai quyền | Lỗi kiểm chứng không bị coi là thành công một phần |

Tên như `C18`, `RULE_KEEP_SIGN_V2`, `REPAIR_DT06_01` là nhãn minh họa do nhóm thử đặt, không phải tên đối tượng chuẩn SAP. Nhật ký thực phải lưu giá trị kỹ thuật thật và người xác nhận. Không tự bịa tên CDS kế toán chỉ vì biết số chứng từ.

### 3.2. Chọn đúng cách lấy lại dữ liệu

**Trường hợp 1: lỗi vận chuyển, trạng thái nguồn còn giữ được.** Kiểm tra hướng dẫn của đúng loại kết nối và đối tượng. Nếu cơ chế hỗ trợ tiếp tục từ trạng thái đã lưu thì dùng cách tiếp tục đó, rồi kiểm chứng phạm vi còn thiếu. SAP phân biệt pause/resume, restart object và các chế độ dừng; restart object có thể bắt đầu lại từ đầu và không được hỗ trợ với một số thiết lập lịch. Vì thế, “chạy lại” trong biên bản phải nêu thao tác thật, không chỉ ghi “bấm Run”. Xem [Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US).

**Trường hợp 2: dòng đã đến nhưng bị biến đổi loại sai.** Khôi phục kết nối không tự làm dòng đã bị lọc xuất hiện lại. Với L2, phải sửa quy tắc bỏ số âm và xử lý lại K2 từ vùng lưu đã kiểm chứng hoặc yêu cầu đọc lại bằng cách nguồn hỗ trợ. Đẩy con trỏ tiếp lên chỉ có thể bỏ qua lỗi cũ. Với L3, phải xác nhận cả K3 lẫn K4 được nhận và áp dụng, không chỉ thấy lần chạy mới có trạng thái hoàn tất.

**Trường hợp 3: không còn dữ liệu phục hồi.** Kiểm tra thời hạn lưu và trạng thái subscriber/request với đội nguồn. Không xóa subscription hoặc sửa mốc bằng tay để thử vận may. Khi không thể lấy lại đúng chuỗi cũ, giữ chặn và thiết kế phương án tái lập đường cơ sở đầy đủ trong vùng thử riêng, có phạm vi và cách chuyển tiếp delta được phê duyệt. Tài liệu [ODP Source System Connection](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US) mô tả recovery gắn với cơ chế ODP và thời hạn giữ dữ liệu có cấu hình; không suy ra dữ liệu cũ luôn còn hoặc mọi kết nối đều dùng ODP.

**Trường hợp 4: chỉ có khả năng lấy ảnh đầy đủ.** Chỉ thay thế một phạm vi nếu đã chứng minh ảnh đó đầy đủ, cô lập được đúng phạm vi và có cách phục hồi được hỗ trợ. Đọc ảnh chưa đủ rồi xóa phạm vi cũ sẽ biến lỗi thiếu thành mất dữ liệu. Không dùng tùy chọn xóa toàn bộ đích như cách sửa mặc định. Tác động của các thiết lập nạp phải được kiểm tra theo [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

Khả năng chạy delta còn tùy nguồn, đích và khóa. SAP liệt kê các tổ hợp được hỗ trợ trong [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html); ví dụ, các đối tượng nguồn CDS/ODP không có khóa chính chỉ hỗ trợ Initial Only theo tài liệu đó. Không biến một nguồn full-only thành delta bằng bộ lọc ngày tự đặt.

## 4. Thiết kế lần thử để lỗi không bị che

### 4.1. Ba lớp phải phân biệt

1. **Dữ liệu tiếp nhận và nhật ký:** giữ mã lượt, bản quy tắc, khóa, giá trị và kết quả từng bản ghi. Có thể có nhiều lần giao nhận cùng khóa trong nhiều lần thử.
2. **Trạng thái hiện hành của tập thử:** một bản ghi đúng cho mỗi khóa trong phạm vi, hoặc cấu trúc tương đương đã được thiết kế theo ngữ nghĩa nguồn. Đây là nơi kiểm tra không nhân dòng và số dư cuối.
3. **Bản được báo cáo tiêu thụ:** chỉ được cập nhật/công bố khi đã qua các cổng kiểm chứng. Lưu riêng trạng thái “đang sửa”, “đã đủ dữ liệu nhưng chưa duyệt”, “đã công bố”.

Không yêu cầu mọi kiến trúc phải có ba bảng vật lý. Có thể là request được quản lý, vùng staging, thế hệ dữ liệu, trạng thái kích hoạt hoặc biện pháp tương đương. Yêu cầu là truy được ba ý nghĩa này và không cho người xem nhầm dữ liệu chưa duyệt với dữ liệu đã nghiệm thu.

Lý do không xóa nhật ký cũ là để giải thích K2 từng bị loại ở bản quy tắc nào. Lý do không nối thẳng mọi lần tiếp nhận vào báo cáo là vì giao lại một bản ghi không phải phát sinh một nghiệp vụ mới. Lý do không đẩy ngay kết quả L2 lên trang tổng là vì nó chỉ sửa A, chưa khôi phục B.

### 4.2. Quy tắc áp dụng lại theo khóa

Đoạn sau là **mã giả thiết kế cho bộ mẫu**, không phải lệnh ghi vào SAP:

```text
require snapshot_reference = C18
require approved_repair_keys = {K2, K3, K4}
require rule_version = RULE_KEEP_SIGN_V2

for each record delivered by the supported recovery path:
    retain delivery metadata and the original signed value
    validate full key, scope, currency, scale and source evidence
    if record is outside approved repair scope:
        stop or quarantine; do not silently widen the repair
    else if the full key is absent in the current test state:
        apply exactly one current record for that key
    else if the current record equals the approved source record:
        mark delivery as already applied; do not add another current row
    else:
        hold for source-version resolution; do not use arrival order as truth

check K1 has not changed
check all four current records against C18
do not release until load, reconciliation and user-access gates pass
```

Trong DT-06, mỗi khóa có một giá trị kiểm soát nên có thể so trực tiếp. Với nguồn thực có cập nhật hoặc xóa, phải dùng quy tắc phiên bản/thứ tự/ngữ nghĩa thay đổi của nguồn và đích; không áp dụng cách “giữ bản đầu” cho mọi ca. Dòng âm K2 là nghiệp vụ đảo đã ghi sổ, **không phải thông điệp xóa K1**. Loại thao tác kỹ thuật và dấu giá trị nghiệp vụ là hai thuộc tính khác nhau.

Không dùng `DISTINCT` ở cuối báo cáo để che dữ liệu nhập trùng. Nó có thể che được hai bản sao giống hệt, nhưng không giải quyết hai phiên bản khác tiền, hoặc phép nối làm nhân dòng. Nếu cần hiển thị tham chiếu bản đảo với hóa đơn gốc, kiểm tra quan hệ theo khóa đầy đủ, số kết quả trước/sau nối và tổng theo từng khóa; đừng tổng lại hóa đơn gốc cho mỗi tham chiếu.

### 4.3. Luồng quyết định

```mermaid
flowchart TD
    A["Chốt C18 và phạm vi K2-K4"] --> B["Lưu hiện trạng chỉ có K1"]
    B --> C["Sửa quy tắc dấu âm và chọn recovery được hỗ trợ"]
    C --> D["Nhận và kiểm tra từng khóa cần bù"]
    D --> E{"Đủ K2, K3, K4 và không lỗi?"}
    E -- "Chưa đủ" --> H["Giữ chặn, lưu bằng chứng và xử lý nguyên nhân"]
    E -- "Đủ" --> F["So C18: bốn khóa và số theo công ty"]
    F --> G["Chạy lại cùng phạm vi, so từng dòng"]
    G --> I{"Số không đổi và quyền đúng?"}
    I -- "Không" --> H
    I -- "Có" --> J["Duyệt công bố, ghi mốc hoàn tất và kiểm tra lịch tiếp"]
```

Mốc hoàn tất ở đây là **mốc kiểm chứng/công bố của nhóm**. Không can thiệp con trỏ kỹ thuật của nguồn bằng việc sửa một nhãn “đã xong”. Nếu hệ thống tự cập nhật checkpoint khi nhận gói, vẫn phải ghi riêng rằng dữ liệu phía báo cáo chưa được nghiệm thu.

## 5. Sản phẩm mẫu: hồ sơ thử nạp bù DT-06

### 5.1. Đầu vào và trình tự thực hiện

Bạn đang xử lý DT-06. Có một vùng thử chỉ chứa K1 và một bản kiểm soát C18 đã được nghiệp vụ xác nhận. Giả sử cơ chế phục hồi được chọn có thể cung cấp lại chính xác K2–K4 và không có thay đổi nguồn ngoài bộ mẫu.

Thực hiện trên bộ giả lập hoặc môi trường thử được phép:

1. Ghi ảnh trước sửa: từng khóa, số dòng, giá trị A/B và tổng. Đặt trạng thái giữ chặn.
2. Viết điều kiện nghiệm thu trước khi chạy. Ghi rõ số dự kiến của lần bù, đích cuối, và lần chạy lại.
3. Áp dụng bản quy tắc giữ số âm. Tiếp nhận K2 ở L2, nhưng chưa đánh dấu cả ca hoàn tất.
4. Tiếp nhận K3 và K4 ở L3. Ghi riêng số đọc/đã áp dụng/thất bại, không suy từ một chỉ báo tổng hợp.
5. Đối chiếu toàn bộ đích hiện hành với C18 theo khóa và số tiền có dấu.
6. Chạy lại cùng phạm vi bù K2–K4. So trạng thái trước và sau lần chạy lại, không chỉ so với số nguồn cuối.
7. Thử truy ngược, lọc theo công ty, xuất tệp và quyền của U-A, U-B, U-AB, U-0 qua kết nối báo cáo thực nếu có môi trường SAP.
8. Lập quyết định công bố hoặc giữ chặn. Nêu kiểm tra lịch kế tiếp và người ký số liệu.

Nếu không có tenant, hoàn thành bảng dự đoán và nhật ký giả lập, nhưng ghi **chưa kiểm chứng tích hợp/quyền thực**. Không đổi một phép tính tay thành kết quả đã chạy Datasphere hoặc SAC.

<details>
<summary>Tự đối chiếu: kết quả từng bước của DT-06</summary>

| Trạng thái | Khóa hiện hành | Dòng A / B | A | B | Tổng dương | Tổng âm | Tổng ròng | Quyết định |
|---|---|---|---:|---:|---:|---:|---:|---|
| Trước sửa | K1 | 1 / 0 | 120 | 0 | 120 | 0 | 120 | Giữ chặn |
| Sau bù L2 | K1, K2 | 2 / 0 | 0 | 0 | 120 | −120 | 0 | Giữ chặn: thiếu cả L3 |
| Sau bù L3 | K1, K2, K3, K4 | 2 / 2 | 0 | 120 | 240 | −120 | 120 | Đủ dữ liệu mẫu; còn thử chạy lại/quyền |
| Sau chạy lại K2–K4 đúng | Vẫn K1, K2, K3, K4 | 2 / 2 | 0 | 120 | 240 | −120 | 120 | Đủ điều kiện số liệu nếu từng khóa cũng khớp |

Lần bù đầu thêm đúng **3 dòng**: −120 + 75 + 45 = **0**. Vì vậy tổng ròng trước và sau đều là 120, nhưng tập dữ liệu và phân bố theo công ty đã thay đổi. Không đòi tổng tăng lên mới coi là có tác dụng.

Lần chạy lại có thể tiếp nhận lại 3 bản ghi hoặc được cơ chế nguồn nhận biết không còn thay đổi; không ép số “đọc” của mọi sản phẩm giống nhau. Điều kiện bắt buộc ở đích hiện hành là **0 dòng mới ngoài tập bốn khóa, 0 thay đổi giá trị**, không có khóa sai và không có dòng lỗi chưa xử lý. Nếu luồng ghi kỹ thuật vẫn thực hiện cập nhật cùng giá trị, số cập nhật kỹ thuật có thể khác 0 nhưng kết quả nghiệp vụ phải bất biến; ghi rõ cách đếm của monitor.

</details>

### 5.2. Nhật ký mẫu cho một lần thử có kiểm soát

| Bước | Hành động và quan sát cần lưu | Kết quả kỳ vọng từ bộ mẫu | Cổng kiểm soát |
|---|---|---|---|
| R0 | Xuất bằng chứng trước sửa, mã C18, bản quy tắc cũ | 1 khóa; A120/B0; lệch A+120/B−120 | Chưa chạy nếu không lưu được hiện trạng |
| R1 | Xác nhận bản quy tắc mới giữ dấu, thử K2 | K2 còn −120, không bị đổi thành +120 hoặc loại | Sai dấu thì dừng trước khi ghi |
| R2 | Xử lý lại L2, lưu mã lượt và dòng thực áp dụng | Thêm 1 dòng; 2 khóa; A0/B0/tổng0 | Chưa công bố; L3 vẫn thiếu |
| R3 | Khôi phục L3, lưu kết quả từng khóa | Thêm 2 dòng; 4 khóa; A0/B120/tổng120 | Không chấp nhận chỉ một khóa của L3 |
| R4 | So toàn bộ tập với C18; kiểm phép nối tham chiếu | Không thiếu/thừa/sai giá trị; không nhân dòng | Đạt đối soát dòng và từng công ty |
| R5 | Chạy lại K2–K4, giữ cùng bản kiểm soát và quy tắc | Trạng thái hiện hành giống hệt R4 | Tính lặp an toàn được chứng minh |
| R6 | Mở báo cáo mới đúng bản dữ liệu; thử bốn tài khoản | Đúng quyền ở số tổng, truy ngược, lọc, xuất | Không dùng preview quản trị thay cho phép thử này |
| R7 | Người có trách nhiệm ký, xác nhận lịch tiếp, công bố lại | Có mốc dữ liệu và bằng chứng nhất quán | Mới ghi mốc hoàn tất/công bố |

Trong nhật ký thực, thêm giờ bắt đầu/kết thúc, thời gian truy vấn, mã đối tượng và người thử cho mỗi dòng. Mốc dữ liệu C18 không thay bằng giờ kết thúc R7. Nếu một phép thử lỗi, lưu kết quả lỗi và mã thử lại, không xóa dòng cũ để bảng chỉ còn trạng thái xanh.

### 5.3. Biên bản mẫu đã điền và quyết định bàn giao

Đây là **sản phẩm hoàn chỉnh ở mức bộ giả lập**, lấy đầu vào K1 và C18, đi qua quy tắc sửa, hai lượt bù, phép chạy lại rồi kết thúc bằng quyết định cụ thể. Không phải biên bản một lượt chạy SAP thực. Ký hiệu R0–R7 là các bước bằng chứng của mục 5.2, không phải mã run do tenant cấp.

| Trường biên bản DT-06 | Nội dung đã điền từ bộ mẫu |
|---|---|
| Chuẩn và phạm vi | C18, 18:00 ngày 30/06/2026, múi giờ Việt Nam; S1, 06/2026, 0L, A/B, triệu VND; khóa như mục 2.1 |
| Trước sửa | Chỉ K1=+120; A có 1 dòng/ròng120, B có 0 dòng; lệch A+120/B−120 dù tổng lệch0 |
| Nguyên nhân và bản sửa | L2 loại K2 vì dấu âm; L3 chưa chạy. Bản RULE_KEEP_SIGN_V2 giữ dấu nghiệp vụ; phạm vi khôi phục K2–K4, bảo vệ K1 |
| Kết quả bù dự kiến đã tính | R2 thêm K2=−120: 2 dòng/tổng0, còn giữ chặn. R3 thêm K3=+75 và K4=+45: 4 dòng/tổng120 |
| Tập đích cuối dùng bàn giao | K1=+120, K2=−120, K3=+75, K4=+45; mỗi khóa đúng một dòng; A=0, B=120; dương240/âm−120/ròng120 |
| Đối soát và chạy lại giả lập | So hai chiều với C18 không thiếu/thừa/sai giá trị; áp dụng lại K2–K4 theo quy tắc mục 4.2 giữ nguyên bốn khóa và từng số dư; K1 không đổi |
| Quyền cần ký ở hệ thống thực | U-A: hai dòng A/ròng0; U-B: hai dòng B/ròng120; U-AB: bốn dòng/ròng120; U-0: không xem chi tiết hoặc tổng hợp. Hiện chưa có bằng chứng kết nối thực, truy ngược/lọc/xuất hoặc thời gian truy vấn |
| Quyết định cuối của hồ sơ này | **Đạt kỳ vọng số học của bộ mẫu; giữ chặn công bố thực.** Chưa có mã run/request, phép thử quyền thực, chữ ký người xác nhận hoặc kết quả lịch kế tiếp để ký phát hành |
| Bàn giao phần còn chờ | Phát triển xác nhận khóa, dấu và cơ chế phục hồi được hỗ trợ; phân tích chạy đối soát/quyền và lưu thời gian truy vấn; nghiệp vụ ký công thức, số A/B; vận hành bổ sung giờ dừng/chạy bù, lịch tiếp và thời điểm công bố khi đủ bằng chứng |

Ba quyết định thiết kế làm hồ sơ có thể kiểm tra lại:

1. **Chỉ bù K2–K4 nhưng so cả K1–K4:** giảm phạm vi sửa mà vẫn phát hiện tác động phụ lên K1; chỉ truy vấn ba khóa cần bù sẽ không chứng minh dòng đúng được bảo vệ.
2. **Tách nhật ký giao nhận khỏi tập hiện hành:** giữ được dấu vết K2 từng bị loại và các lần giao lại, đồng thời ngăn cùng khóa được tính thành nhiều giao dịch; không xóa lịch sử để tạo vẻ “sạch”.
3. **Tách đạt số học khỏi được công bố:** một hồ sơ giả lập đầy đủ vẫn kết luận giữ chặn nếu chưa thử kết nối/quyền thực. Mốc nghiệp vụ hoàn tất không thay thế hay cho phép sửa con trỏ delta kỹ thuật.

**Nhánh ngoại lệ của sản phẩm:** Nếu L3 chỉ có K3 rồi dừng, biên bản phải kết thúc ở 3 khóa, A0/B75/tổng75 và giữ chặn; không điền kết quả bốn dòng vào dòng kết luận. Khi thử lại, nhận biết K3 đã áp dụng rồi mới nhận K4; kết thúc đúng 4 khóa/tổng120, không phải 5 dòng/tổng195. Ghi lần lỗi và lần thử lại riêng; trường hợp mất khả năng truy hồi K2 xử lý theo mục 7.5, không tạo dòng điều chỉnh giả.

## 6. Truy vấn đối soát chỉ đọc

### 6.1. Chuẩn bị tập so sánh

Các tên `SRC_C18` và `TGT_TEST` dưới đây là **quan hệ minh họa**, không phải bảng chuẩn của SAP. Chỉ ánh xạ chúng vào bản đọc được phép trong môi trường thử. `SRC_C18` chứa đúng bốn dòng kiểm soát ở mục 2; `TGT_TEST` là trạng thái hiện hành tại bước đang xét. Hai phía phải có cùng phạm vi kỳ/sổ/công ty, hạt, tiền tệ và đơn vị. Trường `AMOUNT_MVND` là số thập phân có dấu theo triệu VND, không phải tên measure nguồn.

Các truy vấn dùng cú pháp SQL thông dụng phù hợp để diễn giải trên SAP HANA, không thao tác checkpoint và không ghi dữ liệu. Điều chỉnh định danh/mô hình theo nơi thực thi được cho phép. Không xuất rộng dữ liệu chỉ để làm bài.

Trước hết chặn khóa thiếu và giá trị thiếu; không thay tiền NULL bằng 0 để “khớp”:

```sql
SELECT *
FROM TGT_TEST
WHERE SOURCE_SYSTEM IS NULL OR COMPANY_CODE IS NULL
   OR FISCAL_YEAR IS NULL OR DOCUMENT_NO IS NULL OR ITEM_NO IS NULL
   OR AMOUNT_MVND IS NULL OR CURRENCY IS NULL;
```

Kỳ vọng không có dòng. Lặp kiểm tra tương tự với bản kiểm soát. Khi đưa vào hệ thống thực còn phải kiểm tra chuỗi rỗng/giá trị không hợp lệ theo kiểu trường và quy ước nguồn; `IS NULL` không bao phủ tất cả lỗi khóa.

### 6.2. Kiểm tra trùng trước khi nối hai tập

```sql
SELECT SOURCE_SYSTEM, COMPANY_CODE, FISCAL_YEAR,
       DOCUMENT_NO, ITEM_NO, COUNT(*) AS N
FROM TGT_TEST
GROUP BY SOURCE_SYSTEM, COMPANY_CODE, FISCAL_YEAR, DOCUMENT_NO, ITEM_NO
HAVING COUNT(*) <> 1;
```

Sau hoàn tất hoặc sau chạy lại, kết quả phải rỗng. Kiểm tra tính duy nhất ở cả `SRC_C18` trước khi so. Đếm `COUNT(*)` để tính mọi dòng; `COUNT(AMOUNT_MVND)` bỏ qua giá trị NULL nên không dùng riêng nó làm số dòng kiểm soát. Xem định nghĩa [COUNT Function (Aggregate)](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?locale=en-US&state=PRODUCTION&version=2.0.08).

### 6.3. Liệt kê thiếu, thừa hoặc sai giá trị

Sau khi hai cổng trên đạt, so theo năm thành phần khóa:

```sql
SELECT
    COALESCE(S.SOURCE_SYSTEM, T.SOURCE_SYSTEM) AS SOURCE_SYSTEM,
    COALESCE(S.COMPANY_CODE, T.COMPANY_CODE) AS COMPANY_CODE,
    COALESCE(S.FISCAL_YEAR, T.FISCAL_YEAR) AS FISCAL_YEAR,
    COALESCE(S.DOCUMENT_NO, T.DOCUMENT_NO) AS DOCUMENT_NO,
    COALESCE(S.ITEM_NO, T.ITEM_NO) AS ITEM_NO,
    S.AMOUNT_MVND AS SOURCE_AMOUNT,
    T.AMOUNT_MVND AS TARGET_AMOUNT,
    S.CURRENCY AS SOURCE_CURRENCY,
    T.CURRENCY AS TARGET_CURRENCY,
    CASE WHEN S.SOURCE_SYSTEM IS NULL THEN 'EXTRA_IN_TARGET'
         WHEN T.SOURCE_SYSTEM IS NULL THEN 'MISSING_IN_TARGET'
         ELSE 'VALUE_MISMATCH' END AS DIFF_TYPE
FROM SRC_C18 S
FULL OUTER JOIN TGT_TEST T
  ON S.SOURCE_SYSTEM = T.SOURCE_SYSTEM
 AND S.COMPANY_CODE = T.COMPANY_CODE
 AND S.FISCAL_YEAR = T.FISCAL_YEAR
 AND S.DOCUMENT_NO = T.DOCUMENT_NO
 AND S.ITEM_NO = T.ITEM_NO
WHERE S.SOURCE_SYSTEM IS NULL OR T.SOURCE_SYSTEM IS NULL
   OR S.AMOUNT_MVND <> T.AMOUNT_MVND
   OR S.CURRENCY <> T.CURRENCY;
```

Kỳ vọng trước sửa có K2, K3, K4 là `MISSING_IN_TARGET`; sau L2 còn K3, K4; sau L3 và sau chạy lại không có dòng chênh lệch. Vì đã chặn NULL ở bước đầu, phép so giá trị không bỏ lọt trường hợp tiền thiếu. Cần đối chiếu thêm các trường ảnh hưởng công thức/bộ lọc thực như ngày hạch toán, sổ và loại dòng; ở bộ mẫu chúng cố định theo hợp đồng. Khớp tiền nhưng sai ngày làm dòng rơi khỏi báo cáo cũng không đạt.

Để chứng minh không có tác động ngoài phạm vi, so bản trước/sau của các khóa được bảo vệ, ít nhất K1 trong bộ mẫu; trong ca thực bổ sung vùng lân cận theo phạm vi tác động đã phê duyệt. Không chỉ chạy truy vấn đã lọc đúng ba khóa cần bù rồi kết luận không có khóa khác bị đổi.

### 6.4. Số kiểm soát độc lập với so khóa

```sql
SELECT COMPANY_CODE,
       COUNT(*) AS ROW_COUNT,
       SUM(CASE WHEN AMOUNT_MVND > 0 THEN AMOUNT_MVND ELSE 0 END) AS POSITIVE_SUM,
       SUM(CASE WHEN AMOUNT_MVND < 0 THEN AMOUNT_MVND ELSE 0 END) AS NEGATIVE_SUM,
       SUM(AMOUNT_MVND) AS NET_SUM
FROM TGT_TEST
GROUP BY COMPANY_CODE
ORDER BY COMPANY_CODE;
```

Sau hoàn tất: A có 2 dòng, dương 120, âm −120, ròng 0; B có 2 dòng, dương 120, âm 0, ròng 120. Tổng hai công ty có 4 dòng, dương 240, âm −120, ròng 120. Trước sửa truy vấn nhóm không trả dòng B; bảng trình bày có thể nối danh sách công ty dự kiến để hiển thị B với số dòng 0. Giữ cột số dòng để không đồng nhất tập rỗng với số dư 0.

Số tổng là lớp kiểm tra bổ sung, không thay thế so từng khóa. Cùng số dòng và cùng tổng vẫn có thể là một khóa bị mất và một khóa khác bị lặp.

## 7. Thử hỏng có chủ đích trong vùng giả lập

Những tình huống sau là **các nhánh thử độc lập**, mỗi nhánh bắt đầu từ trạng thái chỉ rõ. Không cộng dồn số của nhiều nhánh vào DT-06 chuẩn.

### 7.1. L3 dừng sau K3

Bắt đầu từ sau L2: K1, K2 đã đúng. Nếu L3 mới ghi K3 rồi dừng thì đích có 3 khóa, A0, B75, tổng75. L3 chưa đạt dù tác vụ kế tiếp có thể chạy.

Nếu lần thử lại nối thêm cả K3 (+75) và K4 (+45) vào đích mà không nhận biết K3 đã có, sẽ có **5 dòng**, B195 và tổng195. Cách đúng phải đưa trạng thái hiện hành về bốn khóa, B120, tổng120. Nhật ký tiếp nhận có thể chứa hai lần K3 nhưng báo cáo không được coi đó là hai giao dịch.

### 7.2. Chạy lại nhân cả cặp bù trừ

Bắt đầu từ đích chuẩn đã đủ bốn khóa. Một lỗi ghi thêm K1 và K2 tạo ra sáu dòng, tổng dương 360, tổng âm −240, tổng ròng vẫn120. A vẫn ròng0, B vẫn120. Vì thế, ngay cả kiểm số theo công ty cũng chưa đủ: phải kiểm số dòng, số lần xuất hiện theo khóa và tổng dương/âm.

### 7.3. Một khóa thiếu, một khóa lặp nhưng số tổng vẫn đúng

Bắt đầu từ bản đủ bốn khóa, giả sử bản kiểm thử riêng thay K4 (+45) bằng một bản sao K3 được sửa thành +45. Có bốn dòng và tổng120, nhưng trùng khóa K3, thiếu K4, và một giá trị K3 không khớp nguồn. Đây là dữ liệu lỗi tổng hợp để thử cổng, không phải sửa dữ kiện nguồn DT-06. Kiểm tra duy nhất theo khóa và so hai chiều phải phát hiện lỗi.

### 7.4. Nguồn phát sinh sau C18

Nếu trong môi trường thật xuất hiện thay đổi sau 18:00, không lén cộng nó vào C18 để làm đối soát “mới nhất”. Chọn một trong hai cách có kiểm soát: giữ ảnh C18 và thử đúng phạm vi đó, hoặc lập mốc kiểm soát mới kèm tập nguồn và kỳ vọng mới. Lưu quan hệ giữa hai bản, không ghi đè bằng chứng cũ. Bài này không thêm chứng từ mới vào bốn dòng chuẩn.

### 7.5. Không đủ khả năng truy hồi

Nếu K2 đã bị lọc và vùng lưu cũng không giữ, việc Resume L3 không chứng minh K2 đã được phục hồi. Ghi trạng thái thiếu K2, A120 thay vì0, và chặn công bố. Tìm đường đọc lại được hỗ trợ hoặc thiết kế tái lập đầy đủ với đội nguồn. Không tạo một dòng điều chỉnh −120 không có khóa chứng từ để làm tổng bằng120: nó có thể che lỗi mà phá truy ngược.

## 8. Ma trận nghiệm thu và các cổng phát hành

| Mã | Thử nghiệm | Kết quả phải đạt hoặc hành động khi lỗi |
|---|---|---|
| T01 | Đối soát trước sửa theo công ty | Thấy A lệch +120, B lệch −120; không chấp nhận tổng lệch0 |
| T02 | Sửa điều kiện giữ dấu âm | K2 vẫn −120, không bị loại, không thành +120 |
| T03 | Chỉ hoàn thành L2 | 2 khóa, A0/B0/tổng0; giữ chặn vì L3 chưa có |
| T04 | Hoàn thành L2 và L3 | 4 khóa; A0/B120; ròng120; đúng ba dòng thiếu đã được nạp |
| T05 | So tổng dương và âm | 240 và −120; không chỉ nhìn ròng120 |
| T06 | So từng khóa/thuộc tính | Không thiếu/thừa/sai số, tiền tệ, ngày và trường dùng lọc |
| T07 | Bảo vệ dòng đang đúng | K1 giữ nguyên khóa, số tiền và thuộc tính kiểm soát |
| T08 | Chạy lại cùng K2–K4 | Trạng thái hiện hành vẫn đúng bốn dòng; mọi số theo công ty bất biến |
| T09 | Dừng L3 sau K3 rồi thử lại | Từ ba khóa/tổng75 về bốn khóa/tổng120, không thành năm dòng/tổng195 |
| T10 | Nhân cặp K1/K2 trong nhánh thử | Cổng trùng khóa/số dòng phát hiện dù ròng vẫn120 |
| T11 | Nối tham chiếu gốc–đảo | Không tăng số dòng doanh thu hoặc số tiền qua phép nối |
| T12 | Khóa thiếu hoặc tiền NULL | Dừng/cách ly và ghi rõ lỗi; không thay bằng0 để vượt cổng |
| T13 | Khóa ngoài phạm vi sửa | Không tự áp dụng hoặc mở rộng phạm vi; điều tra và phê duyệt riêng |
| T14 | Hai giá trị cho cùng khóa | Giữ chặn để xác minh phiên bản nguồn, không chọn bản tới sau tùy ý |
| T15 | U-A | Chỉ hai dòng A; tổng0, kể cả truy ngược và xuất trong quyền |
| T16 | U-B | Chỉ hai dòng B; tổng120; không được xem chi tiết hoặc tổng của A |
| T17 | U-AB | Bốn dòng, tổng120; lọc A0/B120 đúng |
| T18 | U-0 | Không xem được chi tiết hoặc tổng hợp; không rò số qua xuất/lọc |
| T19 | Báo cáo tiêu thụ sau duyệt | Dùng đúng bản dữ liệu, bộ lọc kỳ/sổ và kết nối; không phải ảnh cũ |
| T20 | Lịch kế tiếp sau sửa | Không nạp lặp, không bỏ lượt; trạng thái và mốc dữ liệu tiếp nối có bằng chứng |

Với T15–T18, số liệu “đúng” không đủ nếu tài khoản chưa đi qua đường kết nối thực. Có thể lưu mỗi phép thử gồm tài khoản/nhóm quyền, kết nối, bản mô hình, bộ lọc, thao tác, thời gian truy vấn và bằng chứng đã che dữ liệu không được phép chia sẻ. SAP có cơ chế lọc theo tiêu chí người dùng bằng data access control, nhưng cách thiết lập và đường tiêu thụ cần được kiểm tra theo kiến trúc thực; xem [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html).

Lưu ý phạm vi của data access control theo tài liệu SAP: không áp dụng tính năng này cho file space; quyền mức dòng của view còn trong chính space có thể bị vượt qua bởi các đường truy cập được cấp tại đó. Cần kiểm đường view được chia sẻ sang space khác hoặc được tiêu thụ bên ngoài, chẳng hạn SAC, thay vì suy rằng một lần preview đã bảo vệ mọi đường truy cập. Xem [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html).

Không dùng kết quả tài khoản quản trị để ký thay quyền U-A/U-B. Nếu kết nối dùng danh tính kỹ thuật, phải xác minh cách ánh xạ danh tính và cách giới hạn dữ liệu ở đường tiêu thụ, thay vì suy quyền từ một lần preview. Trên báo cáo, tổng120 của U-B không chứng minh người đó nhìn được A; trước sửa U-B không có dòng khác với U-A sau sửa có hai dòng bù trừ.

## 9. Đọc monitor và lập bằng chứng bàn giao

### 9.1. Không nhầm ba loại “xong”

- **Xong kỹ thuật:** tác vụ hoặc object kết thúc theo trạng thái sản phẩm. Có thể chưa qua lớp biến đổi, kích hoạt hoặc lớp tiêu thụ cần thiết trong kiến trúc của bạn.
- **Xong dữ liệu:** tập hiện hành đạt C18 theo từng khóa, từng công ty, dấu và lần chạy lại. Với ca mẫu, bốn dòng và ba tổng 240/−120/120 là các con số phải có.
- **Xong công bố:** quyền và báo cáo tiêu thụ đã được thử; nghiệp vụ ký số; vận hành đã ghi lịch tiếp và mốc công bố lại.

Với SAP Datasphere, đọc chi tiết flow/object/run thay vì chỉ dựa vào một dòng tổng hợp. Lưu số liệu monitor theo đúng ý nghĩa sản phẩm, cùng truy vấn đích và bản nguồn. Tài liệu [Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) hướng dẫn xem trạng thái và tải chi tiết lần chạy phục vụ điều tra. Không suy ra số dòng nghiệp vụ cuối từ tổng bản ghi kỹ thuật nếu nguồn có nhiều thay đổi cho cùng khóa.

Với luồng đi qua BW/4HANA, ghi request/đối tượng xử lý, trạng thái xử lý và khả năng nhìn thấy dữ liệu ở lớp truy vấn thực. Với SAC hoặc lớp tiêu thụ khác, ghi mô hình, kết nối và trạng thái làm mới phù hợp với loại kết nối thực. Đây là yêu cầu kiểm chứng đường đi, không phải khẳng định mọi kiến trúc đều phải chạy cùng một chuỗi công cụ.

### 9.2. Hồ sơ bàn giao ngắn nhưng đủ tái lập

| Mục bằng chứng | Nội dung phải truy được |
|---|---|
| Chuẩn nghiệp vụ | Công thức có dấu, kỳ/sổ, tiền tệ/đơn vị, C18 và người xác nhận |
| Dữ liệu nguồn | Bốn khóa kiểm soát, tên đối tượng và quyền được phép đọc |
| Hiện trạng lỗi | Chỉ K1; A+120/B−120 chênh so nguồn; ảnh trước sửa |
| Nguyên nhân | Quy tắc loại số âm tại L2, L3 bị bỏ qua khi dừng |
| Bản sửa | Phiên bản quy tắc, phạm vi K2–K4, cơ chế phục hồi và điều kiện áp dụng |
| Lần bù | Mã từng run/request, số dòng thực áp dụng L2=1, L3=2 trong mẫu |
| Đối soát | Kết quả theo khóa và theo A/B; tổng dương/âm/ròng; trường bộ lọc |
| Chạy lại | Phạm vi, mã lượt mới; ảnh trước/sau không đổi; không trùng khóa |
| Quyền và tiêu thụ | Kết quả từng tài khoản, truy ngược/lọc/xuất, thời gian truy vấn |
| Vận hành tiếp | Thời điểm dừng, chạy bù, lịch kế tiếp, người xác nhận và mốc công bố |

Người phụ trách nghiệp vụ ký công thức và số đúng theo công ty. Nhóm phát triển bàn giao khóa dòng, quy ước bản đảo và bản sửa. Nhóm phân tích lưu đối soát và phép thử quyền. Nhóm vận hành ghi thao tác dừng/chạy bù, kiểm tra lịch kế tiếp và công bố lại. Thiếu chữ ký hoặc thiếu phép thử tích hợp phải ghi là phần còn chờ, không đánh dấu đạt chỉ vì mẫu số học đúng.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách xử lý đúng phạm vi |
|---|---|---|
| Tổng nguồn và đích cùng120 nên bỏ qua | Hai công ty sai ngược chiều | So A/B và tập khóa trước khi chạy |
| Chỉ sửa L2 rồi phát hành | B vẫn thiếu, tổng tạm0 | Giữ chặn đến khi L3 và các cổng khác đạt |
| Bỏ dòng âm để tránh “số doanh thu âm” | Mất bản đảo nghiệp vụ | Giữ dấu theo công thức đã ký |
| Giữ dòng đảo nhưng loại gốc | Làm A thành −120 thay vì0 | Cộng cả gốc và đảo đúng phạm vi |
| Giao lại là nối thêm dòng | Tạo doanh thu lặp hoặc cặp bù trừ che lặp | Phân biệt nhật ký giao nhận với trạng thái hiện hành |
| Dùng số chứng từ làm khóa duy nhất | Có thể nhập nhằng công ty/năm/hệ thống/dòng | Dùng đủ hạt đã xác nhận |
| Kéo con trỏ tới18:00 | Bỏ vĩnh viễn phần chưa xử lý; không sửa được L2 đã loại | Phục hồi bằng cơ chế nguồn hỗ trợ; ghi mốc nghiệm thu riêng |
| Dùng restart như resume | Có thể khởi tạo lại từ đầu hoặc không được hỗ trợ | Kiểm chế độ run, tác động và tài liệu đúng kết nối |
| Xóa sạch đích để chạy lại nhanh | Mất cả vùng đúng và bằng chứng | Cô lập vùng thử, có ảnh đầy đủ và phương án khôi phục trước thay thế |
| So ảnh nguồn mới với đích C18 | Sai lệch do khác mốc bị tưởng là lỗi nạp | Chốt cùng bản kiểm soát hoặc mở ca mốc mới |
| Dùng `DISTINCT` chữa nhân dòng | Che lỗi nhập hoặc phép nối | Sửa nguyên nhân tại lớp áp dụng/quan hệ theo khóa |
| Xem quản trị đạt rồi ký quyền | Không kiểm tra được giới hạn của người dùng thật | Thử từng tài khoản qua kết nối tiêu thụ |
| Chỉ xem trạng thái flow | Không biết đúng khóa, dấu, số dòng hiện hành | Ghép monitor, truy vấn đích và bằng chứng nguồn |
| Sửa số tổng bằng bút toán giả | Không truy được về chứng từ nguồn | Phục hồi đúng ba dòng thiếu; không tạo khóa thay thế |

## 11. Bài thực hành

Các bài tập dùng DT-06 trừ khi ghi rõ là nhánh thử riêng. Trả lời trước khi mở đáp án.

1. Viết hợp đồng phạm vi trong sáu dòng: chuẩn nguồn, bộ lọc, khóa, tập cần bù, tập phải bảo vệ và điều kiện công bố. Vì sao tập cần bù khác tập kiểm chứng?
2. Tính số dòng và A/B/tổng ở ba thời điểm: trước sửa, sau L2, sau L3. Tổng của riêng ba dòng bù bằng bao nhiêu? Việc tổng cuối không đổi có hợp lý không?
3. Trong nhánh thử L3 dừng sau K3, người vận hành chạy lại L3 bằng cách nối thêm K3 và K4. Tính số dòng, B và tổng sai; nêu cổng phát hiện.
4. Sau hoàn tất, thêm lại K1 và K2 vào nhánh giả lập. Vì sao kiểm ròng theo công ty có thể đều đạt? Nêu ba phép kiểm không bị qua mặt.
5. U-B xem tổng120, U-A xem tổng0, quản trị xem tổng120. Đã đủ ký quyền chưa? Nêu bằng chứng còn thiếu, đặc biệt với U-0 và chức năng xuất.
6. Cơ chế phục hồi L3 còn dùng được nhưng K2 không còn trong vùng lưu và không thể đọc lại bằng cách đã chọn. Bạn có được đánh dấu C18 hoàn tất không? Viết thông báo bàn giao ngắn gồm điều đã xong, phần thiếu và quyết định.

<details>
<summary>Gợi ý đáp án bài tập</summary>

1. C18 tại18:00 ngày30/06/2026; S1, kỳ06/2026, 0L, A/B, VND triệu; khóa hệ thống/công ty/năm/chứng từ/dòng; bù K2–K4; bảo vệ K1; chỉ công bố sau đủ bốn khóa, A0/B120, không lặp khi chạy lại và quyền đúng. Kiểm chứng phải bao phủ dòng đang đúng để phát hiện tác động phụ, không chỉ ba dòng mới.
2. Trước: 1 dòng, A120/B0/tổng120. Sau L2: 2 dòng, A0/B0/tổng0. Sau L3: 4 dòng, A0/B120/tổng120. Ba dòng bù có tổng −120+75+45=0, nên tổng cuối không đổi là đúng. Số dòng và phân bố đã được sửa.
3. Trước thử lại có K1/K2/K3: 3 dòng, B75. Nối K3/K4 thêm2 dòng thành5, B75+75+45=195 và tổng195. Cổng trùng khóa thấy K3 lặp; so nguồn thấy dư một bản K3; số B sai. Cách áp dụng an toàn phải giữ một K3 và thêm K4, kết thúc4 dòng/tổng120.
4. Thêm cặp có ròng0 nên A vẫn0, B vẫn120. Nhưng có6 dòng thay vì4; K1/K2 mỗi khóa xuất hiện2 lần; dương360/âm−240 thay vì240/−120. Ba lớp kiểm này phát hiện lỗi dù số ròng đúng.
5. Chưa đủ. Cần danh sách khóa được xem của từng tài khoản, cấm chéo A/B, truy ngược, lọc, xuất qua kết nối thực và mốc dữ liệu đúng. U-0 không xem được chi tiết lẫn tổng hợp hay tệp xuất. Tài khoản quản trị chỉ giúp xem toàn cảnh, không chứng minh quyền người dùng. U-A phải thấy hai dòng bù trừ chứ không phải trang trống được trình bày thành0.
6. Không. Có thể ghi: “L3 đã khôi phục hai dòng B, B=120. K2 của A chưa lấy lại được; A còn120 thay vì0. Giữ chặn C18, chưa ghi mốc hoàn tất; cần đội nguồn xác nhận đường phục hồi K2 hoặc phương án tái lập được hỗ trợ.” Nếu K1/K3/K4 đều có thì đích hiện tại3 dòng, tổng240, không phải120.

</details>

## 12. Câu hỏi tự kiểm tra

1. Một nguồn chỉ hỗ trợ Initial Only có thể được coi là delta nếu thêm bộ lọc giờ ghi sổ không? Vì sao?
2. Dòng âm K2 có phải thông điệp kỹ thuật yêu cầu xóa K1 không?
3. Vì sao số “đã đọc” trên monitor có thể khác số dòng hiện hành mà không tự chứng minh lỗi?
4. Tại sao kiểm NULL phải được thực hiện trước phép so tiền dùng toán tử `<>` trong SQL?
5. Có được chọn bản đến sau cùng làm bản đúng khi hai bản có cùng khóa nhưng khác giá trị không?
6. Nếu nguồn có thay đổi sau C18, có nên thay bản kiểm soát cũ bằng ảnh mới để khỏi giữ nhiều bản không?
7. Khi hệ thống tự ghi checkpoint sau nhận gói, điều đó cho phép nhóm ghi “đã công bố” ngay chưa?

<details>
<summary>Gợi ý đáp án câu hỏi tự kiểm tra</summary>

1. Không. Bộ lọc nghiệp vụ chỉ giới hạn tập đọc, không tạo cơ chế bắt thay đổi, trạng thái subscriber hay ngữ nghĩa delta mà nguồn không hỗ trợ. Phải chọn phương án Initial Only phù hợp hoặc đường nguồn thực sự hỗ trợ delta.
2. Không. K2 là dòng bản đảo đã ghi sổ −120 và vẫn có khóa riêng; K1=+120 phải còn để tổng có dấu của A bằng0. Xóa K1 rồi giữ K2 làm A sai thành−120.
3. Monitor có thể đếm các lần giao nhận hoặc cập nhật cùng khóa, còn tập hiện hành chỉ giữ một trạng thái đúng mỗi khóa. Cần đọc định nghĩa chỉ số và đối chiếu từng khóa; chênh số đếm không tự chứng minh đúng hoặc sai nghiệp vụ.
4. So sánh với NULL không trả về TRUE như so với một giá trị tiền thông thường, nên bộ lọc chỉ dùng phép khác nhau có thể bỏ lọt dòng thiếu tiền. Chặn NULL ở cả hai phía trước, không đổi NULL thành0 để ép khớp.
5. Không chọn chỉ theo thứ tự đến. Phải xác minh phiên bản/thứ tự thay đổi được nguồn và đích hỗ trợ; khi chưa xác định được bản đúng thì giữ chặn. Gói đến muộn có thể là phiên bản cũ chứ không phải nghiệp vụ mới.
6. Không ghi đè âm thầm. Giữ C18 để tái lập lần thử, hoặc mở mốc kiểm soát mới có tập nguồn và kỳ vọng riêng, lưu quan hệ giữa các bản. So nguồn mới với đích cũ sẽ trộn lỗi khác mốc vào lỗi thiếu dữ liệu.
7. Chưa. Checkpoint phản ánh trạng thái kỹ thuật theo sản phẩm, không thay đối soát dữ liệu, thử chạy lại, quyền và chữ ký nghiệp vụ. Nhật ký phải giữ riêng trạng thái chờ nghiệm thu/công bố; không sửa checkpoint thủ công để biểu diễn sự phê duyệt.

</details>

## 13. Checklist nghiệm thu trước khi công bố lại

- [ ] Cùng kỳ 06/2026, sổ0L, hệ thốngS1, A/B, VND và đơn vị triệu.
- [ ] Bản kiểm soát C18 và múi giờ đã được ghi, không nhầm với giờ chạy bù.
- [ ] Khóa đầy đủ và hạt dữ liệu được xác nhận ở đường nguồn/đích thực.
- [ ] Bằng chứng trước sửa còn nguyên, gồm lệch theo A/B chứ không chỉ tổng.
- [ ] Nguyên nhân loại số âm đã được sửa, K2 giữ−120.
- [ ] Cơ chế phục hồi phù hợp nguồn/kết nối/chế độ nạp và còn điều kiện sử dụng.
- [ ] Nhật ký lưu mã từng lượt, bản quy tắc và số dòng thực áp dụng.
- [ ] L2 đã phục hồi đúng K2, không được coi là toàn ca đã xong.
- [ ] L3 có đủ K3/K4, không còn phần đã dừng chưa xử lý.
- [ ] Đích hiện hành có đúng bốn khóa; K1 không đổi; không có khóa thừa.
- [ ] A có2 dòng/tổng0; B có2 dòng/tổng120; không nhầm tập rỗng với số dư0.
- [ ] Tổng dương240, tổng âm−120, tổng ròng120.
- [ ] Đối soát hai chiều từng khóa/giá trị và thuộc tính dùng lọc đều đạt.
- [ ] Phép nối gốc–đảo không nhân dòng hoặc nhân số tiền.
- [ ] Chạy lại cùng phạm vi đã được thử; trạng thái cuối không đổi.
- [ ] U-A/U-B/U-AB/U-0 đã thử đủ số tổng, truy ngược, lọc, xuất qua kết nối thực.
- [ ] Có người xác nhận công thức/số liệu; mọi phần chưa thử thực đều được ghi rõ.
- [ ] Lịch kế tiếp và phụ thuộc đã kiểm, có kế hoạch tránh ghi chồng/bỏ lượt.
- [ ] Chỉ sau các cổng trên mới ghi mốc hoàn tất và thời điểm công bố lại.

## 14. Ghi nhớ

**Kết luận:** DT-06 chỉ đạt khi ba dòng thiếu được phục hồi về đúng bốn khóa, số theo từng công ty đúng, chạy lại không đổi và đường người dùng được kiểm chứng. Một tổng120, một flow màu xanh hay một lần preview quản trị đều không thay thế được chuỗi bằng chứng đó.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu sản phẩm chính thức để xác minh hành vi theo phiên bản/kết nối thực. Các trang SAP Datasphere là tài liệu cloud và có thể thay đổi; đối chiếu release tenant, loại space, nguồn/đích và chế độ nạp trước khi áp dụng. Mục COUNT được dẫn theo SAP HANA Platform 2.0 SPS 08, không tự coi mọi runtime Datasphere là cùng bản SQL. Các số120/0/240 và tập K1–K4 là dữ liệu giả lập DT-06 của bài, không lấy từ SAP.

1. [Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): phân biệt tiếp tục, khởi động lại, dừng và các giới hạn theo chế độ lịch.
2. [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): kiểm thiết lập run và tác động nạp trước khi chọn phương án chạy bù.
3. [Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): kiểm khả năng Initial/Delta và ràng buộc của tổ hợp kết nối.
4. [ODP Source System Connection](https://help.sap.com/docs/SUPPORT_CONTENT/bwdabc/3519028830.html?locale=en-US): ngữ cảnh provider/subscriber, recovery và thời hạn lưu trong ODP; chỉ áp dụng khi kiến trúc thực dùng ODP.
5. [COUNT Function (Aggregate)](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?locale=en-US&state=PRODUCTION&version=2.0.08): phân biệt số dòng với số biểu thức không NULL trong SQL HANA.
6. [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): lọc dữ liệu theo tiêu chí người dùng; cần kiểm riêng đường tiêu thụ thật.
7. [Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): bằng chứng ở cấp flow/run và chi tiết điều tra, bổ sung cho đối soát dữ liệu.
8. [SAP S/4HANA Cloud Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a98e5ffdf47c44d9a845dca01a18bd82.html): khi triển khai phải đối chiếu đối tượng được cho phép dùng và đường trích xuất của đúng loại nguồn, không suy từ tên CDS.

