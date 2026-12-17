# Tạo mã lượt nạp và ghi nhận khoảng dữ liệu đã đọc

> **Trọng tâm bài học:** tạo hồ sơ cho từng lượt nạp để từ một số trên báo cáo có thể lần về đúng phạm vi nguồn, lần thực thi, phiên quy tắc và các dòng thực sự đã áp dụng. **Nguyên tắc cốt lõi:** mã lượt chỉ tạo khả năng nhận diện, không tự chứng minh đã đọc đủ hoặc ghi đủ; phải phân biệt khoảng dự kiến, khoảng đã xác minh và mốc được phép công bố.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mã đợt dữ liệu, mã lần thực thi, mã gói giao nhận, định danh nguồn và phiên công bố.
2. Ghi khoảng đọc có đủ vai trò thời gian, múi giờ, dấu biên, bộ lọc và cơ sở theo dõi thay đổi.
3. Thiết kế nhật ký tách số dự kiến, số đã đọc, số bị loại, số đã ghi và số đã đối soát.
4. Giải thích vì sao tổng doanh thu khớp nhưng nhật ký vẫn phải chặn mốc hoàn tất.
5. Lập hồ sơ chạy bù và chạy lại giữ nguyên dấu vết cũ, khóa chứng từ và phạm vi quyền.

## 1. Mã lượt nạp phải trả lời được câu hỏi nào?

Một người dùng thấy doanh thu kỳ tháng 6 là 120 triệu đồng. Tác vụ gần nhất có trạng thái hoàn tất. Hai dữ kiện này chưa trả lời được:

- 120 được tạo từ những chứng từ nào?
- Đã nhận hết các thay đổi tới mốc 18:00 hay mới chạy xong một tác vụ?
- Một dòng đảo bị loại ở nguồn, ở bộ lọc hay ở phép ghi đích?
- Công ty B không phát sinh, không có quyền đọc, hay lượt của B chưa chạy?
- Sau lần mất kết nối, dòng đã ghi trước đó có bị cộng lại không?
- Số đang xem thuộc phiên đã đối soát hay thuộc ứng viên chưa công bố?

Bài học này thiết kế **sổ theo dõi lượt nạp có thể kiểm chứng** trong chuỗi chứng từ SAP → đường trích xuất được hỗ trợ → Datasphere hoặc BW/4HANA → báo cáo. Các tên bảng, mã tác vụ, trường và trạng thái minh họa là quy ước của tình huống học tập. Không mặc định SAP đã có sẵn một bảng hay một API mang các tên đó.

Phạm vi bài là nhận diện và lưu bằng chứng. Bài không hướng dẫn tự đặt lại subscription, xóa hàng đợi, sửa checkpoint nội bộ SAP hoặc chỉnh bút toán thật. Khi đưa vào hệ thống, dùng giao diện giám sát và thủ tục vận hành phù hợp đúng sản phẩm, edition, release, nguồn và consumer.

### 1.1. Ba sự thật có thể khác nhau

| Sự thật cần lưu | Câu hỏi | Ví dụ |
|---|---|---|
| Thực thi kỹ thuật | Tiến trình nào chạy, khi nào, kết thúc ra sao? | Attempt A1 trả trạng thái kỹ thuật hoàn tất |
| Xử lý dữ liệu | Nhận và áp dụng những dòng nào? | Đọc một dòng, loại một dòng âm, ghi không dòng |
| Độ đầy đủ nghiệp vụ | Đủ tập chứng từ theo hợp đồng chưa? | Chưa, thiếu chứng từ đảo −120 |

Không ghi đè một sự thật bằng sự thật khác. Một attempt có thể **thành công kỹ thuật nhưng FAIL đối soát**. Một attempt lỗi kết nối có thể đã ghi một phần; cũng không được suy rằng lỗi nghĩa là không ghi gì.

### 1.2. Đường truy vết cần đi cả hai chiều

- Từ báo cáo: phiên công bố → tập đợt dữ liệu được chấp nhận → attempt có thẩm quyền → gói/biên nguồn → khóa chứng từ.
- Từ sự cố nguồn: object/subscription hoặc request → các attempt bị ảnh hưởng → đợt dữ liệu còn hở → báo cáo nào phải giữ phiên cũ hoặc gắn cảnh báo.

Chỉ lưu thời điểm cập nhật trên dashboard không đủ tạo hai đường truy vết này.

## 2. Chọn đúng loại mã, không gộp mọi thứ vào RunId

### 2.1. Bốn lớp nhận diện của hồ sơ học tập

| Lớp | Mục đích | Quy tắc mẫu | Không dùng để thay thế |
|---|---|---|---|
| `LogicalBatchId` | Một phạm vi dữ liệu cần hoàn thành | `DT06-L2` giữ nguyên qua chạy bù | Khóa chứng từ hoặc native request ID |
| `AttemptId` | Một lần cố gắng xử lý phạm vi đó | `DT06-L2-A1`, `DT06-L2-A2` khác nhau | Chứng nhận đợt đã đầy đủ |
| `DeliveryId` | Một lần nhận/gói dữ liệu theo cơ chế cụ thể | Giữ ID do tuyến cung cấp hoặc ID do tầng thu nhận sinh | Dòng nghiệp vụ duy nhất |
| `PublicationId` | Một phiên số liệu đã được duyệt để xem | `DT06-P18-R1` gắn tập khóa/contract cố định | Thời điểm refresh trình duyệt |

`L1`, `L2`, `L3` trong DT-06 là các **lượt logic dự kiến**. Không cần ép chúng thành ba run SAP độc lập. Một flow chạy dài có thể phục vụ nhiều lượt kiểm soát; một lượt logic cũng có thể cần nhiều attempt hoặc nhiều request nguồn. Vì vậy cần quan hệ ánh xạ thay vì giả định một-một.

Ví dụ:

```text
LogicalBatch DT06-L2
  Attempt DT06-L2-A1 -> NativeRun NATIVE-X / Object OBJ-R
  Attempt DT06-L2-A2 -> NativeRun NATIVE-Y / Object OBJ-R

NativeRun NATIVE-Z
  phục vụ các gói của DT06-L2 và DT06-L3
  mỗi ánh xạ giữ phạm vi và bằng chứng riêng
```

Các giá trị `NATIVE-X/Y/Z` chỉ là nhãn giả lập. Khi chạy thật, chép định danh thực từ giao diện được hỗ trợ; không điền các nhãn này vào hồ sơ sản xuất.

### 2.2. Quy tắc sinh mã

Một thiết kế dùng được cần bảo đảm:

1. Mã không trùng trong phạm vi đã công bố, kể cả hai scheduler chạy cùng giây.
2. Có thể nối attempt mới về đúng đợt logic cũ.
3. Có thể phân biệt môi trường kiểm thử và sản xuất, space, flow/object và phiên cấu hình.
4. Mã được giữ nguyên qua các log của cùng attempt, không sinh mã mới cho mỗi dòng cảnh báo.
5. Không nhúng mật khẩu, token, dữ liệu cá nhân hoặc số tiền nhạy cảm vào mã.

Có thể dùng UUID hoặc định danh bền vững do nền tảng cấp; chính sách triển khai quyết định cách tạo. Dấu thời gian chỉ nên là thuộc tính và nhãn hỗ trợ đọc, không phải cơ chế duy nhất chống trùng. Hai lần chạy cùng phút không phải cùng attempt.

Phạm vi định danh native nên có đủ ngữ cảnh, chẳng hạn:

```text
Environment + Tenant/Space + Flow/Object + NativeRunId
```

Đây là mô hình nhận diện của hồ sơ, không phải định dạng khóa bắt buộc của API SAP. Nếu native ID chỉ duy nhất trong một object, bỏ object khỏi khóa sẽ làm hai run không liên quan bị nối nhầm.

### 2.3. Không tạo mã SAP giả khi chưa có lần chạy

L3 bị bỏ qua không có nghĩa là đã có native run trả 0 dòng. Ghi bản kế hoạch `DT06-L3`, `ExecutionState=SKIPPED`, lý do dừng và thời điểm phát hiện; `NativeRunId` và số đã đọc để trống có ngữ nghĩa **chưa có quan sát**.

Khi chạy bù L3, tạo attempt mới rồi gắn native ID thực mà consumer trả. Không sửa bản kế hoạch cũ thành một lần chạy thành công giả, không tái sử dụng ID của L2.

### 2.4. Mã lượt không phải khóa ghi hiện trạng

Khóa nghiệp vụ của DT-06 gồm:

```text
SourceSystem + CompanyCode + FiscalYear + AccountingDocument + LineItem
```

Nếu cần phân biệt ledger trong dữ liệu triển khai thì contract phải giữ ledger theo hạt nguồn. Fixture này đã cố định sổ `0L`; không được suy rằng mọi nguồn SAP đều có cùng khóa.

Một bản giao lại có thể mang `AttemptId` khác nhưng cùng khóa nghiệp vụ. Nếu lấy `AttemptId` làm một phần khóa hiện trạng rồi cộng tất cả attempt, dòng cũ sẽ trở thành doanh thu mới. Ngược lại, bỏ `AttemptId` khỏi nhật ký sẽ mất bằng chứng đã thử bao nhiêu lần. Giữ hai loại khóa ở hai mô hình đúng mục đích.

## 3. Ghi khoảng đọc bằng một hợp đồng, không bằng hai ô From và To

### 3.1. Tối thiểu phải biết khoảng đó đo cái gì

| Thuộc tính hợp đồng | Ý nghĩa | Ví dụ của bài |
|---|---|---|
| Phạm vi nghiệp vụ | Các dòng phải có trong báo cáo | Kỳ 06/2026, 0L, doanh thu có dấu |
| Đối tượng và hạt nguồn | Đọc từ đâu, một dòng là gì | Nguồn dòng chứng từ được phép dùng |
| Vai trò ngày | Trường nào quyết định kỳ báo cáo? | Ngày hạch toán |
| Cơ sở chia lượt | Cách tổ chức fixture | Giờ ghi sổ ngày 30/06 tại Việt Nam |
| Múi giờ và độ chính xác | Diễn giải đúng instant/biên | +07:00, chính xác tới giây trong bài |
| Dấu biên | Có lấy dòng đúng bằng mốc không? | L2: sau 17:00 đến hết 17:30 |
| Biên nguồn thực | Nguồn/consumer theo dõi thay đổi ra sao? | Token/request/subscription được tuyến hỗ trợ cung cấp |
| Danh tính và quyền | Phạm vi nào được đọc và được xem? | Tài khoản thu nhận được duyệt, người xem theo A/B |
| Phiên quy tắc | Bộ lọc, mapping, schema nào đã chạy? | `RULE-OLD` loại âm; `RULE-FIXED` giữ dấu |
| Mốc đối soát | Đang so cùng trạng thái nào? | Tới 18:00 cho đúng tập fixture |

Trong bài, các khoảng giờ L1–L3 mô tả nhật ký thử. **Không dùng giờ ghi sổ làm lời cam kết rằng đó là timestamp CDC, thứ tự commit hoặc watermark đúng của nguồn SAP.** Một chứng từ ghi nhận muộn có thể mang ngày hạch toán cũ; cơ chế theo dõi thay đổi phải được xác minh riêng.

### 3.2. Tách khoảng dự kiến, khoảng quan sát và khoảng đã xác nhận

- `PlannedScope`: hệ thống định xử lý phạm vi nào.
- `ObservedSourceBoundary`: bằng chứng nguồn đã thực sự đọc/nhận tới đâu, nếu có.
- `DurableAppliedBoundary`: phần đã áp dụng bền vững ở đích theo semantics của tuyến.
- `VerifiedCoverage`: phần đã đối soát đủ dòng và quy tắc theo contract.
- `PublishedCoverage`: phần đã được phép công bố cho người xem.

Các trường này là khái niệm thiết kế. Có nền tảng không lộ trực tiếp một token tương ứng mỗi khái niệm. Khi đó ghi `NOT_AVAILABLE` kèm cách chứng minh thay thế và giới hạn, không biến giờ kết thúc job thành vị trí nguồn để lấp ô trống.

```text
planned tới 18:00
  không suy ra received tới 18:00
received tới một biên
  không suy ra đã durable apply cùng biên
đã apply
  không suy ra đã đúng filter/đủ khóa
đã đối soát dữ liệu
  không suy ra đã kiểm xong quyền và được công bố
```

### 3.3. Quy ước biên của DT-06

Đối với bốn dòng của fixture ngày 30/06:

- L1 nhận các dòng đến hết 17:00.
- L2 nhận sau 17:00 đến hết 17:30, biểu diễn `(17:00, 17:30]`.
- L3 nhận sau 17:30 đến hết 18:00, biểu diễn `(17:30, 18:00]`.

Một dòng đúng 17:30 chỉ thuộc L2 trong quy ước này. Nếu một tầng dùng `>= 17:30` cho L3, dòng đúng biên có thể bị giao hai lần. Nếu cả hai tầng đều dùng `< 17:30` và `> 17:30`, dòng đúng biên có thể mất. Đây là ca biên độc lập; **không thêm một dòng 17:30 vào tổng chuẩn DT-06**.

Khi chuyển thành UTC, ngày 30/06/2026 17:00, 17:30 và 18:00 tại Việt Nam tương ứng 10:00Z, 10:30Z và 11:00Z cùng ngày. Giữ cả vai trò thời gian và zone khi lưu. Không đổi khóa kỳ tháng 6 chỉ vì máy vận hành hiển thị một zone khác.

### 3.4. Phạm vi lịch sử và phạm vi delta không cùng nghĩa

Một initial có thể là snapshot của trạng thái tại một biên nguồn. Delta tiếp theo có thể biểu diễn thay đổi theo request/position; không nhất thiết là các dòng có PostingDate mới hơn biên initial. Hồ sơ cần lưu:

- Contract định nghĩa baseline nào được tạo.
- Generation/subscription nào nối từ baseline đó.
- Đoạn thay đổi nào đã được bảo toàn và áp dụng.
- Hành vi khi chạy lại một đoạn, đổi filter hoặc khởi tạo lại.

Không tự chuyển một khoảng nguồn đang được engine quản lý thành SQL lọc ngày và gọi đó là cùng phạm vi. Việc đặt lại luồng theo thủ tục được duyệt có thể tạo generation mới; mã generation phải phản ánh sự thay đổi ấy.

## 4. Thiết kế nhật ký đủ để đối soát mà không đếm trùng

### 4.1. Sơ đồ luồng bằng chứng

```mermaid
flowchart TD
    P["Phạm vi dự kiến và contract"] --> L["LogicalBatchId"]
    L --> A["AttemptId mới"]
    A --> N["Native run và object thực"]
    N --> R["Bằng chứng nguồn và số đã đọc"]
    R --> F["Phiên filter và mapping"]
    F --> W["Gói đã áp dụng và khóa nghiệp vụ"]
    W --> C["Đối soát khóa số và dấu"]
    C --> Q{"Đủ phạm vi và đúng quyền?"}
    Q -->|"Không"| H["Giữ lỗi và chặn công bố"]
    H --> A
    Q -->|"Có"| V["Manifest phiên công bố"]
    V --> B["Báo cáo và export đúng phiên"]
```

Sơ đồ thể hiện quan hệ truy vết; không yêu cầu một transaction database bao phủ được cả SAP nguồn, consumer và dashboard. Cách bảo đảm commit và công bố phải được thiết kế theo hệ thống cụ thể.

### 4.2. Ba nhóm bản ghi của mô hình học tập

**Nhóm A — kế hoạch/đợt logic.** Giữ `LogicalBatchId`, contract, scope, expected boundary, lịch dự kiến và chủ xử lý. Bản ghi tồn tại ngay cả khi lượt chưa chạy. Đây là cách nhìn thấy một khoảng bị bỏ qua thay vì chỉ nhìn log của các job đã có.

**Nhóm B — attempt và quan sát.** Giữ `AttemptId`, đợt logic, native mapping, thời gian bắt đầu/kết thúc, trạng thái kỹ thuật, phiên quy tắc, số đếm ở từng tầng và tham chiếu bằng chứng. Lần sửa lỗi có attempt mới; quan sát cũ không bị xóa.

**Nhóm C — manifest phạm vi đã chấp nhận.** Giữ phạm vi, generation, tập khóa hoặc bằng chứng tái tạo tập, số kiểm soát, các attempt có thẩm quyền và phiên công bố. Manifest không phải phép cộng tùy ý mọi attempt thành công.

Hồ sơ lớn có thể dùng thêm bảng quan hệ gói/khóa, bảng ngoại lệ và bảng ánh xạ phiên. Mục tiêu là trả lời được câu hỏi, không phải sao chép sơ đồ này thành schema SAP mặc định.

### 4.3. Đặt tên số đếm theo tầng

| Chỉ tiêu mẫu | Đếm gì? | Lưu ý |
|---|---|---|
| `ExpectedBusinessRows` | Số dòng hợp đồng kỳ vọng tại cùng mốc | Cần oracle/bằng chứng nguồn có thẩm quyền |
| `ReadRows` | Bản ghi tầng đọc thực sự quan sát | Chưa chắc là số khóa nghiệp vụ mới |
| `RejectedRows` | Dòng không qua quy tắc của attempt | Phải có lý do, không gộp với “nguồn rỗng” |
| `AcceptedRows` | Dòng đầu vào hợp lệ cho bước áp dụng | Khác số insert |
| `InsertedKeys` | Khóa mới được tạo ở hiện trạng | Không cộng với update để suy số dòng cuối |
| `UpdatedKeys` | Khóa có thay đổi đã áp dụng | Một khóa có thể được sửa nhiều lần |
| `UnchangedKeys` | Giao lại nhưng không đổi hiện trạng | Vẫn có thể là đọc hợp lệ |
| `FailedOrUnresolvedRows` | Dòng chưa xác định đã áp dụng hay chưa | Không tự điền bằng 0 sau timeout |
| `CurrentPhysicalRows` | Số dòng vật lý trong tập hiện trạng | So với distinct để bắt trùng |
| `CurrentDistinctKeys` | Số khóa nghiệp vụ khác nhau | Khớp count vẫn chưa chứng minh field đúng |

Trong fixture đơn giản, tại một attempt đã phân loại hết đầu vào, có thể kiểm `ReadRows = AcceptedRows + RejectedRows`. Đây là quy tắc của bước xử lý đã định nghĩa, không phải đẳng thức phổ quát giữa mọi metric của SAP. Hệ thống có before-image, after-image, gói kỹ thuật, nhiều object hoặc các nhánh khác phải có quy tắc đối chiếu riêng.

Không suy `ReadRows = InsertedKeys`. Chạy lại cùng hai dòng có thể đọc 2, chấp nhận 2, insert 0, unchanged 2. Đó là kết quả mong đợi khi cùng phiên dữ liệu được áp dụng lặp đúng cách.

### 4.4. Số tiền đi cùng đơn vị, dấu và phạm vi

Với mỗi tập kiểm soát, lưu ít nhất:

- Mã tiền/đơn vị và căn cứ measure.
- Tổng dương, tổng âm và tổng có dấu.
- Số dòng, số khóa phân biệt và khóa thiếu/thừa.
- Phân rã theo công ty trong phạm vi được phép.
- Mốc nguồn/đích, phiên contract và quy tắc đang đối chiếu.

Không cộng tổng của L1, L2 cũ, L2 chạy bù và mọi lần replay để làm “doanh thu đã nạp”. Các tổng attempt mô tả lưu lượng xử lý. Tổng hiện trạng mô tả một sản phẩm dữ liệu ở một phiên.

### 4.5. Biểu diễn dữ kiện chưa biết

| Tình huống | Cách lưu đúng | Cách lưu sai |
|---|---|---|
| L3 chưa chạy | Không có quan sát đọc; lý do SKIPPED | ReadRows=0 như thể đã đọc nguồn |
| Attempt mất kết nối sau gửi gói | Phần đã commit được xác minh riêng; phần còn lại UNRESOLVED | Cả gói chắc chắn chưa ghi |
| Chưa có số nguồn độc lập | Expected chưa xác minh, cổng đầy đủ còn HOLD | Expected bằng số đích cho khớp |
| Tài khoản không được phép đọc | Quan sát DENIED đúng contract | “Nguồn không có dòng” |
| Biên nguồn không được giao diện cung cấp | Giới hạn và bằng chứng thay thế | Tự sinh token và gọi là checkpoint SAP |

`0` là một giá trị có bằng chứng. `null`, `NOT_OBSERVED`, `NOT_AVAILABLE`, `DENIED` là những trạng thái khác nhau cần quy ước trong schema. Không dùng một chuỗi trống cho tất cả.

## 5. Ví dụ hoàn chỉnh: mã lượt làm lộ ba dòng thiếu của DT-06

### 5.1. Contract và nguồn kiểm soát

Mã hồ sơ học tập `DT06-LOAD-LOG-V1` theo dõi doanh thu kỳ 06/2026, sổ 0L, múi giờ Việt Nam. Đơn vị trong các bảng là **triệu đồng**, tất cả cùng VND, không có thuế hoặc quy đổi tỷ giá. Measure là tổng giá trị có dấu theo ngày hạch toán. Dấu âm của chứng từ đảo đã nằm trong amount.

| Khóa rút gọn | Hệ/công ty/năm/chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị | Lượt dự kiến |
|---|---|---|---|---:|---|
| K1 | S1/A/2026/61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | S1/A/2026/61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | S1/B/2026/62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | S1/B/2026/62002/10 | 17:50 | INV-B2 | +45 | L3 |

K1 và K2 là hai khóa khác nhau. Không loại K1 chỉ vì đã cộng K2. Bài không hướng dẫn thay amount hoặc xóa bút toán SAP đã hạch toán; đây là đối soát dữ liệu giả lập ở đích.

Oracle tới mốc 18:00:

```text
Công ty A: 120 - 120 = 0,   2 khóa
Công ty B: 75 + 45 = 120,   2 khóa
Toàn phạm vi: 4 khóa, dương 240, âm -120, ròng 120
```

### 5.2. Kế hoạch giữ được khoảng chưa chạy

| LogicalBatchId | Phạm vi của fixture | Kỳ vọng nguồn | Generation logic | Tiêu chí hoàn tất |
|---|---|---|---|---|
| DT06-L1 | Đến hết 17:00 | K1, 1 dòng/+120 | G1 | K1 đúng một bản, đủ giá trị |
| DT06-L2 | (17:00, 17:30] | K2, 1 dòng/−120 | G1 | Giữ K2 âm, không xóa K1 |
| DT06-L3 | (17:30, 18:00] | K3/K4, 2 dòng/+120 | G1 | Đủ hai khóa B, không cộng lặp |

`G1` là nhãn thế hệ của mô hình học tập. Khi triển khai, phải ánh xạ tới baseline/subscription và vòng đời thật của tuyến; không coi nhãn G1 là một ODQ subscription có sẵn.

### 5.3. Nhật ký trước sửa: job xanh nhưng phạm vi chưa đầy đủ

Giả định quan sát minh họa đã chứng minh tầng đọc L2 nhận K2 rồi quy tắc `RULE-OLD` loại số âm. Không dùng giả định này thay log thực tế khi điều tra hệ thống.

| Lượt/attempt | Kỹ thuật | Read | Rejected | Accepted | Insert | Hiện trạng sau attempt | Đối soát |
|---|---|---:|---:|---:|---:|---|---|
| L1-A1 | COMPLETED | 1 | 0 | 1 | 1 | K1, tổng 120 | PASS phạm vi L1 |
| L2-A1 | COMPLETED | 1 | 1 | 0 | 0 | Vẫn K1, tổng 120 | FAIL: K2 bị loại sai |
| L3 chưa có attempt | SKIPPED trong kế hoạch | Chưa quan sát | Chưa quan sát | Chưa quan sát | Chưa quan sát | Vẫn K1 | HOLD: L3 chưa thực thi |

Bảng không cộng `Read` của L3 như một lần đọc 0. Hồ sơ giữ lý do tác vụ dừng, kế hoạch bị bỏ qua, phiên `RULE-OLD` và khóa K2 trong bằng chứng bị loại được phép xem.

Nếu chỉ truy vấn “các run có COMPLETED”, người vận hành thấy L1 và L2 đều xanh và không thấy L3. Vì thế cần đối chiếu kế hoạch với attempt, không chỉ lọc log lỗi.

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích trừ nguồn |
|---|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 |
| B | 2 | 120 | 0 | −120 |
| Tổng | 4 | 120 | 120 | 0 |

Chênh tổng bằng 0 che đồng thời A bị thừa 120 và B bị thiếu 120. Mã lượt cùng nhật ký chỉ ra ba khóa thiếu chứ không kết luận “không có vấn đề”.

### 5.4. Chạy bù tạo attempt mới, không viết lại lịch sử

Sau khi quy tắc được sửa và đường phục hồi được phê duyệt theo nguồn/consumer:

| Lượt/attempt mới | Quan hệ | Rule | Read/Accepted | Insert/Unchanged | Hiện trạng sau xử lý |
|---|---|---|---|---|---|
| L2-A2 | Sửa lỗi của L2-A1 | RULE-FIXED | 1/1 | 1/0 | K1/K2; A0, B chưa có dòng, tổng0 |
| L3-A1 | Thực thi phạm vi bị bỏ qua | RULE-FIXED | 2/2 | 2/0 | K1–K4; A0/B120, tổng120 |
| L3-A2 | Giao lại cùng phạm vi sau hoàn tất | RULE-FIXED | 2/2 | 0/2 | Vẫn K1–K4; A0/B120, tổng120 |

Tại hàng L2-A2, tổng tạm thời là 0 nhưng chưa được công bố như bản đã đầy đủ tới 18:00. Đã sửa một lỗi không có nghĩa đã xử lý cả L3.

Sau hàng L3-A1, ba dòng mới được nạp bù là K2, K3 và K4. L3-A2 có hai lần đọc lại nhưng không tạo thêm dòng hiện trạng. Tổng Read của mọi attempt ở bảng trước/sau là `1+1+1+2+2=7`, trong khi hiện trạng cuối chỉ có bốn khóa. Cả hai số có thể đúng vì trả lời hai câu hỏi khác nhau.

### 5.5. Một manifest đã điền của phiên đủ dữ liệu

```text
ManifestId: DT06-M18-V1
Contract: DT06-LOAD-LOG-V1
BusinessScope: 06/2026; Ledger 0L; signed revenue; VND
ControlBoundary: 30/06/2026 18:00:00 +07:00
CoverageBasis: bốn khóa oracle DT-06 và bằng chứng từng lượt
AcceptedLineage: L1-A1; L2-A2; L3-A1
ReplayEvidence: L3-A2 không đổi hiện trạng
FailedHistoryRetained: L2-A1; kế hoạch L3 bị bỏ qua
CurrentKeys: K1,K2,K3,K4
PhysicalRows: 4
DistinctBusinessKeys: 4
PositiveAmount: 240
NegativeAmount: -120
NetAmount: 120
CompanyAmount: A=0; B=120
DataReconciliation: PASS_FIXTURE
RuntimeSourceBoundary: NOT_TESTED trong bài học
RuntimeUserAuthorization: NOT_TESTED trong bài học
PublicationDecision: HOLD cho hệ thống thật cho tới khi đủ bằng chứng
```

`AcceptedLineage` không có nghĩa bỏ log L2-A1 và L3-A2. Nó chỉ xác định nguồn gốc hiện trạng được chấp nhận; log lỗi và replay vẫn cần để giải thích đường đi.

### 5.6. Quyết định thiết kế và lý do

1. **Giữ L3 trong kế hoạch dù không có run.** Nếu chỉ có bảng run, một khoảng chưa chạy sẽ vô hình. Plan-to-attempt cho phép nhận diện lỗ hổng.
2. **Tách kỹ thuật và đối soát.** L2-A1 hoàn tất về kỹ thuật nhưng loại sai dòng; ép thành một trạng thái chung làm mất nguyên nhân.
3. **Đổi AttemptId khi chạy bù, giữ LogicalBatchId.** Người xem lần ra được lỗi gốc, quy tắc mới và phạm vi đang sửa; không nhầm lượt mới với giao dịch mới.
4. **Kiểm khóa và công ty bên cạnh net.** DT-06 đã chứng minh net120 trước và sau đều như nhau. Không một tổng cuối nào đủ thay bốn khóa.
5. **Chỉ công bố qua manifest.** Run xong và replay đạt là bằng chứng đầu vào; quyết định công bố còn cần đúng kỳ, quyền, phiên và sự chấp thuận có thẩm quyền.

### 5.7. Cổng nghiệm thu đầu-cuối và ngoại lệ

Các quan sát dưới đây là mô phỏng để hướng dẫn cách kết luận, không phải kết quả đã chạy trên một tenant SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát bắt buộc và quyết định |
|---|---|---|---|
| G1: nhận diện | Ba lượt logic đã lập | Nối kế hoạch với attempt/native mapping | L3 không có run không được hiện thành “đã đọc0”; tìm được hai attempt cũ và một khoảng bị bỏ qua |
| G2: truy nguyên | L2-A1 có Read1/Rejected1 | Tra bằng chứng filter RULE-OLD | Xác định K2−120 bị loại; FAIL đối soát dù kỹ thuật COMPLETED |
| G3: sửa riêng L2 | Đích K1 và phạm vi L2 được bảo toàn | Chạy L2-A2 theo cơ chế được duyệt | Đích K1/K2, A0/tổng0; PASS L2, vẫn HOLD mốc18:00 vì thiếu B |
| G4: hoàn tất L3 | L3 còn K3/K4 phải nhận | Áp dụng L3-A1 và đối soát | B75+45=120; bốn khóa, dương240/âm−120/ròng120; không khóa thiếu/thừa |
| G5: phát lại | Đã có trạng thái G4 | Thực thi L3-A2 cùng dữ liệu | Read2, insert0, unchanged2; vẫn bốn dòng và từng amount; PASS replay fixture |
| G6: quyền | Bốn khóa chuẩn | U-A/U-B/U-AB/U-0 xem và export theo contract | A:2/0; B:2/120; AB:4/120; U-0 không chi tiết/tổng. Không dùng kết quả quản trị ký thay người dùng |
| G7: bàn giao | G1–G6 đạt trong phạm vi đã thử | Lập manifest và phiếu kết luận | Nối đúng lineage, giữ log cũ, ghi phần runtime NOT_TESTED; chỉ người có thẩm quyền cho công bố thật |

**Phiếu quan sát–retest `DT06-LOAD-LOG-V1/M18`:** giữ cả kết quả sai và lượt kiểm lại dưới cùng contract. Bảng sau là quan sát **giả lập**; nhánh timeout bắt đầu riêng từ K1/K2, không cộng vào lịch sử năm attempt chuẩn tại mục 5.4.

| Quan sát/lượt kiểm lại | Bằng chứng và số quan sát giả lập | Quyết định có phạm vi |
|---|---|---|
| LOG-01: L2-A1 và L3 chưa chạy | Chỉ K1; physical=distinct=1, dương120/âm0/net120; A120/B không có dòng; L2 Read1/Rejected1, L3 chưa có quan sát | FAIL đối soát tới18:00 dù net120 khớp; không sửa log thành nguồn rỗng |
| LOG-01-R: dùng L1-A1/L2-A2/L3-A1 rồi replay L3-A2 | Đủ K1–K4 một bản mỗi khóa; A0/B120, dương240/âm−120/net120. Read cộng qua năm attempt là7, nhưng dòng hiện trạng vẫn4 | PASS dữ liệu và replay của fixture; manifest chọn lineage, không cộng amount qua mọi attempt |
| LOG-02: nhánh timeout giữa L3 | Xác minh K3 đã commit; chỉ K1/K2/K3, physical=distinct=3, dương195/âm−120/net75; phản hồi kỹ thuật không đủ xác nhận toàn lô | HOLD phạm vi L3; giữ attempt lỗi, trạng thái bền vững và K4 còn thiếu; không nâng verified/published coverage |
| LOG-02-R: tiếp tục đúng nhánh LOG-02 | Thủ tục được duyệt xử lý phần thiếu/giao lại an toàn; K3=75 và K4=45 đúng một bản, physical=distinct=4, dương240/âm−120/net120; lần replay không đổi từng field | PASS retest fixture, không phải chứng minh khả năng phục hồi của mọi consumer. Net195 hoặc K3 hai bản phải FAIL |

Người phụ trách dữ liệu xác nhận oracle và lineage; vận hành xác nhận ánh xạ native run/biên cùng lịch sử attempt; phân tích xác nhận đối soát và thử quyền. Chỉ bàn giao **PASS tính toán/thiết kế** ở đây. Việc hỗ trợ tuyến, continuity, durable apply, quyền thực tế, thời gian truy vấn và quyết định công bố trên SAP vẫn **NOT_TESTED/HOLD** tới khi có quan sát thật và người có thẩm quyền ký đúng phạm vi; không dùng các nhãn native giả lập để điền hồ sơ sản xuất.

**Ngoại lệ độc lập — dừng giữa L3.**
 Giả sử K3 đã commit nhưng K4 chưa commit, đích là K1/K2/K3, net75. Attempt bị timeout không được ghi `AppliedRows=0` chỉ vì không nhận được phản hồi. Sau khi kiểm chứng phần bền vững, tiếp tục theo thủ tục được hỗ trợ và đạt bốn khóa/net120. Nếu nhận lại K3 rồi append thêm K3/K4, đích sai có năm dòng vật lý, bốn khóa, net195. Hồ sơ phải giữ attempt lỗi, bằng chứng K3 đã áp dụng, attempt phục hồi và đối chiếu sau phục hồi.

**Ngoại lệ độc lập — không còn khả năng đọc lại L2.** Không nhảy mốc hoàn tất tới L3 để làm hàng đợi “hết lỗi”. Ghi phần thiếu K2, giới hạn nguồn/consumer và HOLD phạm vi công bố; đánh giá khởi tạo lại hoặc đường dữ liệu thay thế được hỗ trợ trong một kế hoạch riêng có phê duyệt. Nếu tạo generation mới, giữ liên kết với generation cũ và kiểm toàn phạm vi, không append hai baseline.

## 6. Gắn hồ sơ vào công cụ SAP mà không đánh đồng các định danh

### 6.1. SAP Datasphere: giữ native run bên cạnh mã kiểm soát

Trong Data Integration Monitor, màn hình Flows và Run Details cung cấp log/chi tiết thực thi; tài liệu SAP có hướng dẫn tải chi tiết run cho việc phân tích lỗi. Dùng định danh object/run và mốc từ đúng môi trường làm tham chiếu bằng chứng, rồi ánh xạ tới mã kiểm soát của dự án. Một file log không tự thay bảng đối soát khóa và số tiền. Xem [Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html).

Trước khi kết luận một run “chưa kết thúc” là lỗi, đọc cấu hình Delta Load Run. Tài liệu hiện hành phân biệt chạy dài kiểm tra delta theo interval với xử lý các thay đổi có sẵn khi kích hoạt ở chế độ scheduled rồi hoàn tất. Lưu kiểu chạy thực cùng log; không sao chép kết luận từ một flow có cấu hình khác. Xem [Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

Nếu dùng giao diện API giám sát được hỗ trợ, tài liệu SAP mô tả truy xuất danh sách task run với log ID và trạng thái. Cần kiểm đúng quyền và phiên bản, giữ response thực, không tự giả định `LogicalBatchId` là trường native do SAP trả. Bài không yêu cầu gọi API sản xuất. Xem [Controlling and Monitoring Task Chains and Replication Flows via API](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/5e60730b5b4c45f49e261af6fdaad72b.html?locale=en-US).

### 6.2. ODP: queue, subscription, request và unit là các lớp khác nhau

Với tuyến ODP được phép dùng, lưu đủ nguồn/provider, queue, subscriber/subscription và request/unit có liên quan. SAP mô tả các góc nhìn này trong monitor và cách request liên hệ với đơn vị truyền dữ liệu. Một request kỹ thuật có thể không tương ứng một lượt nghiệp vụ L2 của dự án. Cũng không lấy một số TSN từ đối tượng khác rồi coi là điểm hoàn tất toàn pipeline. Xem [Monitoring Requests in the Delta Queue Monitor](https://help.sap.com/saphelp_gbt10/helpdata/en/72/eb60cd5e984b29a079b58b47d5b178/content.htm?no_cache=true).

Trường hợp sử dụng Datasphere với ODP cần xem hướng dẫn điều tra đúng loại nguồn. Bằng chứng nguồn và consumer được nối bằng định danh thực và phạm vi, không chỉ bằng hai ảnh chụp cùng giờ. Xem [How to check ODQMON for Replication Flow Issues](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518531178.html). Không dùng bài học này để tự gọi một giao diện ODP-RFC không được hỗ trợ hoặc bỏ qua điều kiện consumer.

Không đồng nhất mọi nguồn CDS với một subscription ODP. Hướng dẫn trên tách nhánh ODP SAPI qua ODP với nhánh CDS của replication flow qua RMS; subscription của phép thử trích xuất riêng không tự chứng minh native run Datasphere dùng cùng subscription. Hồ sơ chỉ nối các định danh khi có bằng chứng đúng tuyến; bài không yêu cầu tạo subscriber thử mới.

### 6.3. BW/4HANA: request và lần sửa lỗi không đồng nhất

DTP tạo request và có monitor theo các bước xử lý. Tài liệu SAP cho biết có thể điều hướng bằng TSN/request ID/SID; khi repair một request lỗi, hệ thống tạo run ID mới cho lần thực hiện lại. Vì vậy giữ cả request và run/lần sửa quan sát được thay vì ghi đè lần trước. Không giả định quy tắc repair của DTP áp dụng nguyên xi cho replication flow. Xem [Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html).

Bài không yêu cầu dùng chức năng thay trạng thái tổng thể hay xóa request để sửa chênh lệch. Một thao tác quản trị trạng thái không chứng minh bốn chứng từ đã đúng ở báo cáo.

### 6.4. Quyền trên dữ liệu và quyền trên nhật ký

Bản sao dữ liệu cần thiết kế quyền ở lớp tiêu thụ. SAP Datasphere có data access control cho các đối tượng và không áp dụng mọi khả năng bảo mật cho mọi loại space. Đối chiếu đúng loại đối tượng/space của triển khai. Với view, phải xét cả ranh giới space quản trị/mô hình hóa và đường chia sẻ hoặc tiêu thụ bên ngoài; một preview trong space kỹ thuật không thay phép thử quyền người dùng ở đường báo cáo được bảo vệ. Không cho U-B quyền raw rộng chỉ để người đó đọc log của công ty A. Xem [Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html).

Tách bản tổng quan vận hành khỏi log có chi tiết chứng từ; bản chia sẻ chỉ chứa phạm vi người nhận được đọc. Log tải về có thể chứa thông tin kỹ thuật hoặc dữ liệu nhạy cảm. Lưu tham chiếu được kiểm soát và chính sách lưu giữ; không đưa credential vào mã attempt, JSON minh họa hoặc ảnh chụp bàn giao.

## 7. Quy trình ghi nhận và kiểm chứng một lượt

### 7.1. Trước khi chạy

1. Xác định phạm vi logic, contract version và oracle/bằng chứng nguồn dự kiến.
2. Kiểm tra không có attempt khác đang xử lý cùng phạm vi theo cách gây xung đột. Không chỉ so giờ bắt đầu.
3. Sinh AttemptId mới, nối về đúng LogicalBatchId và ghi lý do RUN/RETRY/BACKFILL đã được duyệt.
4. Lưu danh tính thực thi, source/consumer/object, cấu hình, múi giờ, dấu biên và cơ sở tracking.
5. Giữ snapshot quy tắc hoặc tham chiếu phiên đủ để biết thực sự đã chạy gì; chỉ hash không thay nội dung có thể kiểm tra.

### 7.2. Trong và sau khi chạy

- Gắn native run ID sau khi có bằng chứng nền tảng đã tạo run; giữ tình huống thất bại trước lúc đó riêng.
- Thu số đếm theo cùng định nghĩa, stage và object, không trộn count source với count after-image tại đích.
- Ghi sự kiện rejected với lý do và tham chiếu khóa phù hợp quyền.
- Phân biệt đã gửi, đã nhận và đã áp dụng bền vững; timeout tạo trạng thái cần xác minh.
- Sau xử lý, đối chiếu key set, field/amount theo khóa, dấu, nhóm và phiên.
- Chỉ cập nhật verified coverage khi đủ các cổng. Quyết định published coverage được ghi riêng.

### 7.3. Mẫu truy vấn chỉ đọc để tìm lượt bị bỏ qua

Ví dụ SQL logic cho mô hình nhật ký tự thiết kế; cần điều chỉnh cú pháp và schema khi hiện thực. Không chạy trực tiếp trên các bảng nội bộ SAP.

```sql
SELECT p.logical_batch_id, p.scope_label, p.planned_end,
       a.attempt_id, a.execution_state, a.reconciliation_state
FROM planned_batch p
LEFT JOIN load_attempt a
  ON a.logical_batch_id = p.logical_batch_id
WHERE p.contract_version = 'DT06-LOAD-LOG-V1'
ORDER BY p.logical_batch_id, a.attempt_sequence;
```

Truy vấn hiển thị L3 ngay cả khi không có attempt. Nhưng nhiều attempt của L2 không có nghĩa có hai phạm vi L2 khác nhau. Cần chọn lineage được chấp nhận trong manifest, không lấy tùy ý `MAX(attempt_id)` theo thứ tự chữ cái.

### 7.4. Mẫu kiểm hiện trạng theo công ty

```sql
SELECT company_code,
       COUNT(*) AS physical_rows,
       SUM(CASE WHEN signed_amount > 0 THEN signed_amount ELSE 0 END) AS positive_amount,
       SUM(CASE WHEN signed_amount < 0 THEN signed_amount ELSE 0 END) AS negative_amount,
       SUM(signed_amount) AS net_amount
FROM current_revenue_fixture
WHERE publication_candidate = 'DT06-M18-V1'
GROUP BY company_code;
```

Kết quả chuẩn: A hai dòng/+120/−120/0; B hai dòng/+120/0/120. Kiểm khóa phân biệt và tập thiếu/thừa bằng truy vấn riêng có đủ **toàn bộ** khóa nguồn; không dùng `SUM(DISTINCT signed_amount)` để sửa trùng.

Trước khi aggregate, kiểm `signed_amount` và mã tiền bắt buộc. Nếu một dòng thiếu amount, SUM có thể bỏ qua null và tạo số trông hợp lệ; hồ sơ phải đánh dấu lỗi dữ liệu, không công bố một tổng chưa đầy đủ.

### 7.5. Bộ ca nghiệm thu độc lập

Mỗi hàng bắt đầu từ baseline được ghi. Không cộng số sai của các hàng thành một tình huống chung.

| Ca | Đầu vào/thao tác | Kết quả cần giữ trong hồ sơ |
|---|---|---|
| T01 | Ba lượt dự kiến, L3 không có run | Plan-to-attempt hiện L3 chưa thực thi, không giả Read0 |
| T02 | L2 đọc K2 rồi filter loại âm | Read1/Rejected1, kỹ thuật có thể hoàn tất nhưng đối soát FAIL |
| T03 | Chạy bù L2 | Attempt mới; K1/K2, net0; mốc18:00 còn HOLD |
| T04 | Hoàn tất L3 từ trạng thái T03 | B hai khóa/120, toàn bộ bốn khóa/120 |
| T05 | Replay đúng L3 sau T04 | Read2, insert0, unchanged2; hiện trạng không đổi |
| T06 | Append sai L3 một lần sau T04 | Sáu dòng vật lý, bốn khóa, A0/B240, net240; FAIL |
| T07 | Append thêm riêng K1/K2 sau T04 | Sáu dòng, bốn khóa, net120 nhưng dương360/âm−240; FAIL |
| T08 | Dừng L3 sau K3 đã commit | Net75; không khẳng định cả lô chưa ghi; sau phục hồi đúng về120 |
| T09 | Retry sai T08 bằng append K3/K4 | Năm dòng/bốn khóa, net195; FAIL |
| T10 | Cùng giây có hai trigger | AttemptId khác nhau; chính sách sở hữu phạm vi ngăn công bố chồng |
| T11 | Đọc lại cùng dòng bằng delivery ID mới | Log có giao nhận mới; hiện trạng không sinh doanh thu mới |
| T12 | Thay RULE-OLD bằng RULE-FIXED | Giữ cả version và quan sát cũ; không sửa L2-A1 thành Read0 |
| T13 | Ca biên riêng có dòng đúng17:30 | Chỉ L2 nhận theo quy ước fixture; kiểm không mất/nhân biên |
| T14 | Đổi zone hiển thị sang UTC | Ba biên10:00/10:30/11:00Z; phạm vi và tập khóa không đổi |
| T15 | Nguồn không cung cấp token cần thiết | Ghi giới hạn/bằng chứng thay thế; không bịa checkpoint |
| T16 | Khởi tạo lại tạo generation mới | Không nối mù token/attempt hai generation; kiểm baseline và chuyển tiếp |
| T17 | U-B xem manifest/report/export | Chỉ hai khóa B/net120; không lộ dòng A hoặc tổng ngoài quyền |
| T18 | U-0 yêu cầu tổng | Bị từ chối theo contract; không biến lỗi mạng thành bằng chứng deny |
| T19 | Tổng ròng đúng nhưng amount từng khóa bị bù | Đối chiếu từng field/khóa phát hiện sai; count và net chưa đủ |
| T20 | Thiếu khả năng tái tạo snapshot nguồn cũ | Chưa tuyên bố đối soát cùng phiên; giữ HOLD/phạm vi hạn chế |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc dấu hiệu | Cách sửa có thể kiểm chứng |
|---|---|---|
| Dùng ngày giờ tới phút làm mã duy nhất | Hai attempt bị nhập thành một | Mã duy nhất có phạm vi rõ; thử hai trigger cùng giây |
| Chỉ giữ các job đã chạy | Không thấy L3 bị bỏ qua | Giữ kế hoạch rồi left join với attempt |
| Ghi L3 chưa chạy là đọc0 | Nhầm chưa quan sát với nguồn rỗng | Có trạng thái SKIPPED và số quan sát chưa có |
| Lấy job COMPLETED làm đối soát PASS | L2 loại K2 nhưng vẫn xanh | Hai trạng thái kỹ thuật/nghiệp vụ và cổng riêng |
| Gộp RunId vào khóa doanh thu | Replay thành giao dịch mới | Tách khóa nghiệp vụ và khóa giao nhận |
| Ghi đè attempt lỗi khi retry | Mất bằng chứng RULE-OLD và nguyên nhân | Attempt mới nối về cũ; lịch sử bất biến theo chính sách |
| Cộng tiền của mọi attempt | Tổng lưu lượng thay tổng hiện trạng | Manifest chọn phiên và lineage, so khóa hiện trạng |
| Lấy giờ ghi sổ làm watermark CDC | Bỏ chứng từ có ngày nghiệp vụ cũ nhưng thay đổi mới | Tracking theo tuyến được hỗ trợ, giữ vai trò ngày riêng |
| Lưu From/To không có dấu biên | Mất hoặc trùng dòng đúng17:30 | Ghi zone, precision, toán tử và ca biên độc lập |
| Chỉ so net120 | A thừa/B thiếu bù nhau | So công ty, dương/âm, count và từng khóa |
| Timeout nghĩa là “chưa ghi gì” | Retry gây net195 trong ca dừng L3 | Xác minh durable state, tiếp tục theo thủ tục, retest từng khóa |
| Tự nâng checkpoint sau khi sửa filter | Dòng bị loại không tự trở lại | Xác định phần hở, nạp bù có bằng chứng, không nhảy mốc |
| Giữ token nhưng bỏ generation/object | Dùng vị trí không thuộc cùng luồng | Khóa định danh đầy đủ và cổng kiểm continuity |
| Chia sẻ log rộng quyền để người dùng tự so | Lộ dữ liệu/metadata ngoài phạm vi | Tách hồ sơ vận hành và bản đối soát đúng quyền; không gửi secret |

## Bài thực hành

Các bài dùng DT-06 và triệu đồng/VND, trừ ca biên được nói riêng. Không thao tác SAP thật; hãy lập bảng, truy vấn kiểm chứng hoặc hồ sơ thiết kế.

### Bài 1 — Tạo các mã và quan hệ

Kế hoạch có L1/L2/L3. L1-A1 thành công; L2-A1 đọc một dòng rồi loại vì âm; L3 chưa chạy. Sau sửa, L2 chạy bù một lần và L3 chạy hai lần với cùng hai dòng, lần thứ hai không đổi hiện trạng.

1. Gán LogicalBatchId và AttemptId cho các lần thực thi, nêu hàng nào không có native run.
2. Tính tổng số bản ghi Read của mọi attempt theo dữ kiện bài.
3. Tính số khóa hiện trạng cuối và giải thích vì sao hai con số khác nhau.
4. Nêu lineage cần được manifest chấp nhận mà vẫn giữ lịch sử lỗi/replay.

### Bài 2 — Kết luận từ nhật ký và chênh lệch công ty

Trước sửa, đích chỉ có K1=120. Một báo cáo tổng khớp nguồn120, run L1/L2 đều COMPLETED.

1. Tính chênh đích trừ nguồn cho A, B và tổng.
2. Viết hai phát hiện khác nhau cho L2 và L3, không gọi chung là “nguồn thiếu”.
3. Sau khi chỉ sửa L2, hệ thống có được cập nhật mốc hoàn tất18:00 không? Nêu số/tập khóa làm căn cứ.

### Bài 3 — Chạy lại và dừng giữa lô

Bắt đầu từ trạng thái chuẩn bốn khóa/net120. Đây là ba ca **độc lập**:

- C1 append thêm một lần K3/K4.
- C2 append thêm một lần K1/K2.
- C3 bắt đầu riêng từ trạng thái K1/K2/K3 sau timeout rồi retry bằng cách append K3/K4.

Tính số dòng vật lý, số khóa phân biệt, net và các tổng dấu cần thiết để bắt lỗi. Viết một điều kiện Given–When–Then cho cách phục hồi đúng của C3, gồm bằng chứng giữ lại.

### Bài 4 — Biên đọc không rõ nghĩa

Một hồ sơ ghi `From=17:00, To=17:30`, không có zone, date role, dấu biên hoặc generation. Người vận hành muốn dùng nó để khẳng định CDC đầy đủ.

1. Liệt kê tối thiểu sáu dữ kiện phải bổ sung hoặc giới hạn cần ghi.
2. Theo quy ước L2 của fixture, dòng giả lập riêng đúng17:30 thuộc lượt nào?
3. Chuyển hai biên17:00 và17:30 tại Việt Nam ngày30/06/2026 sang UTC.
4. Vì sao việc điền các thông tin giờ này vẫn chưa chứng minh đó là điểm CDC của nguồn SAP?

### Bài 5 — Hai lần kỹ thuật cùng thành công

Hệ thống ghi:

```text
L2-A1: Execution=COMPLETED, Read=1, Reject=1, Rule=OLD
L2-A2: Execution=COMPLETED, Read=1, Reject=0, Rule=FIXED
```

Người phát triển định sửa L2-A1 thành Reject0 và xóa RuleOLD để báo cáo không có lỗi. Hãy đề xuất cấu trúc/kết luận thay thế, nêu loại bằng chứng nối hai attempt và điều kiện chọn lineage. Có được lấy AttemptId lớn nhất làm bằng chứng nội dung đã đúng không?

### Bài 6 — Manifest, quyền và điều kiện ký

Dữ liệu chuẩn sau sửa có bốn khóa, A0/B120, dương240/âm−120. Người dùng U-B cần mở báo cáo và export; đội vận hành có log rộng hơn. Chưa chạy thử trên tenant SAP, mới tính được fixture.

1. Viết phiếu kết luận ngắn có contract, mốc18:00, số trước/sau và trạng thái đã kiểm chứng/chưa kiểm chứng.
2. Nêu dữ liệu U-B được xem và dữ liệu không nên chuyển cho họ từ log vận hành.
3. Phân công người xác nhận công thức, khóa/bản đảo, đối soát/quyền, lịch/phục hồi.
4. Nêu điều kiện để mở cổng công bố thật thay vì coi PASS fixture là đã nghiệm thu runtime.

## Câu hỏi tự kiểm tra

1. LogicalBatchId, AttemptId, native run ID và PublicationId có thể cùng một giá trị không? Rủi ro khi ép chúng thành một-một là gì?
2. Vì sao một hàng kế hoạch chưa chạy phải có cách biểu diễn khác với một attempt đọc nguồn trả0?
3. ReadRows=2 nhưng InsertedKeys=0 có thể là kết quả đúng không? Cần thêm bằng chứng nào?
4. Một attempt kỹ thuật hoàn tất đã đủ nâng verified coverage hoặc published coverage chưa?
5. Vì sao hai chứng từ120 và−120 phải giữ riêng dù tổng công ty bằng0?
6. Sau timeout, vì sao phải tách received khỏi durable applied và không tự điền mốc cuối?
7. Nhật ký có đủ ID và checksum đã đủ chứng minh đúng cùng phiên nguồn chưa?
8. Giữ net120 và bốn khóa nhưng thay số giữa hai dòng cho bù nhau có được nghiệm thu không?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Ba mã logic DT06-L1/L2/L3; năm attempt L1-A1, L2-A1, L2-A2, L3-A1, L3-A2. L3 trước khi chạy bù chỉ có hàng kế hoạch SKIPPED, chưa có native run và chưa quan sát Read. Tổng Read `1+1+1+2+2=7`; cuối có bốn khóa K1–K4, vì K2 từng bị đọc rồi loại và L3 được giao lại. Lineage hiện trạng chấp nhận L1-A1/L2-A2/L3-A1; giữ L2-A1 để truy nguyên, L3-A2 để chứng minh replay. Không cộng tiền của mọi attempt.

**Bài 2.** A `120−0=+120`; B `0−120=−120`; tổng `120−120=0`. L2 có bằng chứng nhận K2 nhưng loại sai ở filter; L3 không có lần đọc hoàn tất do bị bỏ qua, chưa thể gọi là nguồn rỗng. Sau L2 chỉ K1/K2, A0/net0, thiếu K3/K4. Chỉ phạm vi L2 được hoàn tất; mốc18:00 vẫn HOLD, chưa phát hành phiên đầy đủ.

**Bài 3.** C1: sáu dòng/bốn khóa, A0/B240/net240, dương360/âm−120. C2: sáu dòng/bốn khóa, A0/B120/net120 nhưng dương360/âm−240, sai dù net và công ty khớp. C3: năm dòng/bốn khóa, A0/B195/net195, dương315/âm−120. GWT: Given K3 đã được xác minh commit ở attempt lỗi và K4 còn thiếu, When tiếp tục/giao lại theo semantics hiện trạng được duyệt rồi đối soát cùng biên, Then chỉ K1–K4 mỗi khóa một bản, K3=75/K4=45, dương240/âm−120/net120. Giữ attempt timeout, bằng chứng durable K3, native mapping, phiên rule và kết quả retest; không sửa log để giả rằng lỗi chưa xảy ra.

**Bài 4.** Cần ngày/phạm vi nghiệp vụ, date role, zone, precision, toán tử biên, object/hạt nguồn, danh tính/quyền, rule/schema version, generation/subscription và cơ sở boundary thực phù hợp tuyến. Tối thiểu sáu mục có giải thích đúng. Trong ca biên riêng,17:30 thuộc L2, không đồng thời L3.17:00+07=10:00Z;17:30+07=10:30Z cùng30/06/2026. Đây vẫn chỉ là mô tả cửa sổ fixture; không chứng minh thứ tự commit, change position, retention hoặc khả năng nối initial–delta của một nguồn cụ thể.

**Bài 5.** Giữ nguyên cả hai attempt và kỹ thuật COMPLETED; L2-A1 đối soát FAIL do loại K2, L2-A2 là retest dùng RULE-FIXED. Nối bằng LogicalBatchId, quan hệ sửa lỗi, scope/generation, native run/object và bằng chứng key/amount. Chỉ chọn lineage sau kiểm đủ K2−120, không thay K1 và không mất/trùng dòng. Attempt mới nhất có thể vẫn sai, đang chạy hoặc dùng scope khác; thứ tự mã không thay kiểm chứng. Xóa lịch sử làm mất khả năng biết 120 cũ được công bố trên dữ liệu nào.

**Bài 6.** Phiếu mẫu: “DT06-LOAD-LOG-V1, kỳ06/2026/0L/VND, tổng có dấu theo PostingDate, biên30/06 18:00+07. Trước1 khóa/120, A120/B0; sau4 khóa/120, A0/B120, dương240/âm−120; L2 filter âm và L3 chưa chạy đã có phương án phục hồi. PASS tính fixture và thiết kế; native continuity, runtime apply, query time và quyền thực NOT_TESTED. HOLD công bố thật.” U-B chỉ K3/K4, count2/net120, không dòng A/credential/log ngoài quyền. Nghiệp vụ ký công thức/số công ty; phát triển khóa/quy ước đảo; phân tích đối soát/thử quyền; vận hành điểm dừng, lượt bù, lịch kế tiếp và công bố lại. Khi chạy thật cần actual/bằng chứng từng cổng, đúng snapshot, quyền report/drill/export, replay và sự xác nhận có thẩm quyền trước khi đổi trạng thái công bố.

</details>

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Có thể tình cờ giống nhãn nhưng không nên đồng nhất ngữ nghĩa. Một run dài chứa nhiều cửa sổ; một batch có nhiều attempt, một publication cần nhiều batch. Giữ ánh xạ có phạm vi.
2. Chưa chạy không có quan sát nguồn; đọc0 là kết quả của một attempt với scope/danh tính/biên cụ thể. Điền0 sai sẽ che khoảng bỏ qua.
3. Có: giao lại hai khóa đã áp dụng, accepted2/unchanged2. Cần key set, amount/field, phiên và kết quả không đổi ở hiện trạng, không chỉ count insert0.
4. Chưa. Cần đủ scope, đúng rule, khóa, số, quyền và bằng chứng phù hợp; công bố còn cần manifest và quyết định riêng.
5. Chúng là chứng từ/khóa nghiệp vụ riêng. Gộp mất dòng làm sai truy vết, kiểm dấu và bằng chứng bản gốc–đảo.
6. Nhận/gửi không chứng minh commit. Timeout có thể xảy ra sau một phần ghi; nhảy mốc gây mất dữ liệu, append lại gây trùng.
7. Chưa. ID nhận diện; checksum giúp kiểm bytes theo quy tắc cụ thể nhưng không chứng minh nguồn đầy đủ, đúng quyền, đúng mốc hoặc mapping đúng. Cần snapshot/bằng chứng đủ tái tạo và đối soát ngữ nghĩa.
8. Không. Phải so từng field/khóa có thẩm quyền. Count và net giữ nguyên vẫn che hai dòng sai hoặc một thuộc tính nhóm sai.

</details>

## Checklist nghiệm thu mã lượt và khoảng đọc

- [ ] Có kế hoạch/đợt logic để phát hiện cả khoảng chưa có attempt.
- [ ] Mỗi attempt có định danh duy nhất và quan hệ retry/backfill rõ ràng.
- [ ] Native ID gắn đủ môi trường, object và phạm vi, không tự tạo kết quả SAP giả.
- [ ] Khóa nghiệp vụ không bị thay bằng AttemptId hoặc số tiền.
- [ ] Scope có vai trò ngày, zone, precision, dấu biên, bộ lọc và phiên quy tắc.
- [ ] Tracking nguồn và generation được xác minh; khoảng giờ fixture không giả làm CDC position.
- [ ] Planned, received, durable applied, verified và published không bị dùng thay nhau.
- [ ] Số đếm có định nghĩa theo từng tầng; chưa quan sát khác0 hợp lệ.
- [ ] Nhật ký giữ dòng bị loại/lỗi phù hợp quyền và lý do có thể điều tra.
- [ ] Đối soát đủ khóa, field, công ty, mã tiền và tổng dương/âm/ròng.
- [ ] DT-06 giữ nguyên bốn chứng từ và ba dòng nạp bù, không bỏ bản gốc hoặc đảo dấu lần nữa.
- [ ] Replay và gián đoạn giữa lô được kiểm bằng hiện trạng, không chỉ trạng thái job.
- [ ] Attempt lỗi và retest được giữ liên kết; không sửa lịch sử thành thành công giả.
- [ ] Manifest xác định đúng phiên/lineage, không cộng mọi attempt thành doanh thu.
- [ ] Quyền người xem và log/export được thử riêng; không lộ secret hoặc phạm vi ngoài quyền.
- [ ] Phân biệt PASS fixture với phần runtime chưa kiểm chứng và điều kiện ký công bố thật.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm chứng khả năng giám sát và ngữ nghĩa sản phẩm. Mô hình mã, schema nhật ký, trạng thái, số liệu và hồ sơ DT06-LOAD-LOG-V1 là thiết kế học tập; không phải payload hoặc đối tượng chuẩn SAP. Chọn đúng tài liệu cho edition/release/consumer thực tế trước khi triển khai.

1. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): màn hình giám sát, log và chi tiết run; không thay đối soát nghiệp vụ.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): khác biệt delta interval với scheduled trigger, cần giữ cấu hình khi đọc trạng thái.
3. [SAP Help — Controlling and Monitoring Task Chains and Replication Flows via API](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/5e60730b5b4c45f49e261af6fdaad72b.html?locale=en-US): định danh và thông tin run/log qua giao diện được hỗ trợ; kiểm quyền trước sử dụng.
4. [SAP Help — Monitoring Requests in the Delta Queue Monitor](https://help.sap.com/saphelp_gbt10/helpdata/en/72/eb60cd5e984b29a079b58b47d5b178/content.htm?no_cache=true): khái niệm request và unit trong tài liệu monitor ODP cổ điển; kiểm lại tính năng theo release triển khai.
5. [SAP Help — How to check ODQMON for Replication Flow Issues](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/4518531178.html): nối bằng chứng monitor nguồn với consumer khi điều tra replication flow.
6. [SAP Help — Monitoring Data Transfer Process, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): request, các bước xử lý, run khi repair và khả năng điều hướng giám sát.
7. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): quyền theo dòng và lưu ý theo loại space/đối tượng, dùng cùng kiểm chứng thực tế.
