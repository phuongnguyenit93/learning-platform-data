# Chốt hợp đồng trích xuất có giới hạn và phương án thay thế

> **Trọng tâm bài học:** chốt một hợp đồng trích xuất đủ để người phát triển triển khai, người vận hành xử lý gián đoạn và người dùng hiểu giới hạn của số liệu được công bố. **Nguyên tắc cốt lõi:** một đường lấy dữ liệu chỉ được chấp nhận trong tổ hợp nguồn–đích–chế độ và phạm vi đã có bằng chứng; đổi đường thu nhận không được tự đổi khóa, ngữ nghĩa, quyền hoặc tiêu chuẩn nghiệm thu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết hợp đồng trích xuất tách rõ yêu cầu, khả năng sản phẩm, kết quả đã kiểm chứng và giới hạn còn mở.
2. Chốt hạt dữ liệu, khóa, phạm vi, ngữ nghĩa cập nhật và điểm công bố có thể đối chiếu tới chứng từ.
3. Đặt tiêu chí đo độ mới, tính đầy đủ, chạy lại và phục hồi mà không đồng nhất job thành công với báo cáo đúng.
4. Thiết kế phương án thay thế có điều kiện chuyển tuyến, quyền, mức dịch vụ và cách trở lại tuyến chính.
5. Lập hồ sơ bàn giao có quyết định PASS, FAIL hoặc HOLD đúng phạm vi bằng chứng.

## 1. Hợp đồng trích xuất chốt điều gì?

Nhóm báo cáo muốn “lấy các dòng bán hàng từ SAP sang Datasphere, dùng delta và có tệp dự phòng”. Câu này nêu mong muốn nhưng chưa phải hợp đồng. Nó không trả lời được các câu hỏi quyết định tính đúng:

- Một dòng là đầu chứng từ, dòng hàng hay một phiên bản thay đổi của dòng hàng?
- Dữ liệu nào được lấy, dữ liệu nào bị loại và ai được nhìn thấy từng phần?
- Nguồn có hỗ trợ đường đọc dự kiến trên edition và release đang dùng không?
- Một bản ảnh thay đổi phải thay thế giá trị cũ hay được cộng thêm?
- Dòng không còn xuất hiện là bị xóa, ra khỏi bộ lọc hay chỉ nằm ở trang chưa tải?
- Khi một lần tải dở dang, báo cáo tiếp tục dùng phiên cũ hay nhìn thấy nửa tập mới?
- Tệp dự phòng có cùng định nghĩa không, hay chỉ là một báo cáo tổng hợp nhìn tương tự?
- Ai có quyền chấp nhận việc độ mới giảm từ năm phút thành hai mươi lăm phút?

**Hợp đồng trích xuất** trong bài là một thỏa thuận kỹ thuật–nghiệp vụ có phiên bản, mô tả đầu vào, đầu ra, giới hạn và bằng chứng để chấp nhận một tuyến dữ liệu. Đây không phải tên một object cấu hình SAP. Hợp đồng không tự cấp quyền, không thay tài liệu hỗ trợ sản phẩm và không biến dữ liệu giả lập thành kết quả runtime.

Một hợp đồng tốt giúp người nhận biết cả **được làm gì** lẫn **chưa được kết luận gì**. Ví dụ:

> Tuyến R1 được đề xuất cho tập dòng hiện trạng công ty 1000/2000, tiền EUR, có lịch sử nguồn từ ngày xác định. Phải chứng minh initial, cập nhật, loại dòng và replay qua đúng kết nối trước khi dùng production. Phương án tệp chỉ được công bố ở chế độ suy giảm đã phê duyệt, với snapshot đầy đủ cùng phạm vi.

Câu này có giới hạn kiểm chứng được. Nó khác với “mọi CDS đều tải delta được” hoặc “có CSV thì lúc nào cũng thay được”.

### 1.1. Tách bốn loại phát biểu

| Loại | Ví dụ đúng cách ghi | Bằng chứng cần giữ |
|---|---|---|
| Yêu cầu | Thay đổi đủ điều kiện phải xuất hiện ở báo cáo trong 300 giây ở chế độ thường | Định nghĩa điểm đầu/cuối, chủ yêu cầu và cách đo |
| Khả năng được tài liệu hóa | Một tổ hợp connection/target hỗ trợ một load type trong phiên bản tài liệu được chọn | Trang SAP, phiên bản, ngày kiểm tra và điều kiện liên quan |
| Đã kiểm chứng | Bộ thử S1 trả 11 khóa và 1770 EUR trong môi trường thử được định danh | Đầu vào, query, danh tính, kết quả thực tế và log |
| Giới hạn hoặc điều kiện mở | Chưa đo ở tải lớn; chưa xác nhận thời gian giữ trạng thái nguồn | Điều kiện chặn, người xử lý và cách thử tiếp |

Không chuyển phát biểu từ hàng hai sang hàng ba chỉ vì tài liệu có chữ “supported”. Ngược lại, preview đọc được dữ liệu cũng không chứng minh một đường tích hợp được hỗ trợ cho mục đích triển khai.

### 1.2. Ba trạng thái kết luận

- **PASS trong phạm vi:** các cổng bắt buộc của phạm vi được nêu đã có quan sát phù hợp.
- **FAIL:** có bằng chứng vi phạm, chẳng hạn thiếu khóa, lộ dữ liệu ngoài quyền hoặc replay làm nhân tiền.
- **HOLD:** chưa đủ bằng chứng để kết luận; ví dụ chưa xác minh khả năng delta của nguồn thực. HOLD không phải PASS tạm thời.

Có thể PASS đối chiếu fixture nhưng HOLD triển khai production. Hai kết luận không mâu thuẫn vì chúng nói về hai phạm vi khác nhau.

## 2. Khung hợp đồng đủ để triển khai và kiểm thử

### 2.1. Danh tính tuyến là một tổ hợp, không phải tên connector

Hồ sơ cần giữ ít nhất:

```text
ContractId / ContractVersion
SourceSystem / ClientOrTenant / Edition / Release
SourceObject / ObjectVersion / IntendedUse
Interface / ConnectionType / RuntimeIdentity
TargetSystem / SpaceType / TargetObject / Consumer
LoadType / ChangeSemantics / PublicationMode
ScopeVersion / SchemaVersion / AcceptancePackage
```

Các tên trên là trường logic do bài đề xuất. Khi triển khai, ánh xạ sang object và quyền thực tế. Không tự tạo một endpoint hay gán tên một CDS tiêu chuẩn chỉ từ tên nghiệp vụ.

SAP Datasphere công bố khả năng theo connection, nguồn, đích và load type. Cả phía nguồn lẫn phía đích phải hỗ trợ chế độ được chọn. Vì vậy, hợp đồng không ghi đơn giản “Datasphere có delta”; nó phải chỉ ra tổ hợp nào, đối tượng nào và điều kiện nào được xác minh. [SAP: Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html).

Với nguồn ABAP, cần đối chiếu prerequisite theo release, loại đối tượng và đường sử dụng. Không đem điều kiện của CDS extraction áp nguyên cho ABAP SQL service hoặc ODP, cũng không coi một nguồn dùng được ở on-premise là đương nhiên dùng được ở Public Edition. [SAP: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html).

### 2.2. Nội dung nghiệp vụ và phạm vi dữ liệu

| Nhóm điều khoản | Phải chốt | Ca thử khiến điều khoản có thể bị bác bỏ |
|---|---|---|
| Hạt và khóa | Một dòng hiện trạng, khóa đầy đủ có hệ nguồn/công ty/năm/số dòng theo thiết kế | Hai chứng từ cùng số ở hai công ty không được ghi đè |
| Measure | Amount nào, dấu, tiền tệ, trạng thái và quy tắc cộng | Dòng điều chỉnh âm không bị biến thành delete |
| Thời gian | Vai trò ngày chọn phạm vi, cutoff và snapshot | Dòng có ngày cũ nhưng mới tới không bị mất |
| Bộ lọc | Điều kiện nguồn/đích, null và thay đổi giá trị lọc | Dòng đi ra khỏi phạm vi không còn treo ở đích |
| Cột bắt buộc | Khóa, amount/currency, trạng thái, thông tin thay đổi cần thiết | Tệp thiếu currency không được tự gán EUR |
| Dữ liệu bổ trợ | Mapping master/text và thời điểm tham chiếu | Cập nhật tên không tạo thêm tiền |
| Loại trừ | Trường nhạy cảm, kỳ hoặc tổ chức ngoài hợp đồng | Không thu nhận rộng hơn chỉ để tiện lọc ở dashboard |

Một phạm vi có ngày bắt đầu không tự có ngày kết thúc. Một bộ lọc “đã xác nhận” cũng cần quy tắc cho dòng đã từng được tải rồi chuyển sang “hủy”. Nếu nguồn không phát thay đổi đó qua tuyến đang chọn, phải có cơ chế đối soát hoặc một phương án khác; không ghi điều khoản mà không có cách hiện thực.

### 2.3. Ngữ nghĩa cập nhật phải đi cùng mô hình đích

Hợp đồng phân biệt:

1. **Bảng hiện trạng:** mỗi khóa nghiệp vụ có tối đa một dòng còn hiệu lực tại snapshot.
2. **Nhật ký thay đổi:** có nhiều sự kiện cho một khóa; cần khóa sự kiện và thứ tự áp dụng được bảo đảm theo hợp đồng.
3. **Ảnh chụp đầy đủ:** tập dòng đại diện toàn bộ phạm vi ở một cutoff xác định.
4. **Tập chênh lệch:** chỉ phần thay đổi; không được coi là ảnh đầy đủ.

Không đưa cả bốn loại vào một bảng rồi gọi chung là “raw” mà bỏ cột mô tả. Đích hiện trạng và log sự kiện có thể cùng tồn tại, nhưng số tiền ở log không phải tổng kinh doanh được phép cộng tùy ý.

Trong mô hình replication flow được mô tả bởi SAP, các run setting và khả năng cập nhật phụ thuộc chế độ và tuyến. Hợp đồng phải kiểm chứng hành vi đích thực tế thay vì tự viết quy tắc “mọi lần chạy đều append” hoặc “Initial Only luôn thay sạch mọi dữ liệu”. [SAP: Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html).

### 2.4. Điểm công bố là một điều khoản riêng

Sao chép xong một object chưa chắc đã đủ để công bố báo cáo sử dụng nhiều object. Ví dụ bảng dòng đã mới nhưng mapping phân quyền hoặc tiền tệ còn ở phiên cũ.

Hợp đồng cần chỉ ra:

- tập object nào phải nhất quán cùng phiên;
- cổng chất lượng bắt buộc;
- cách giữ phiên đã công bố khi ứng viên mới bị lỗi;
- định danh phiên mà query/report/export đang dùng;
- cách quay lại phiên trước nếu phát hiện lỗi sau công bố;
- ai có quyền mở cổng, trong điều kiện nào.

Đây là thiết kế của sản phẩm dữ liệu. Không khẳng định SAP tự tạo một giao dịch nguyên tử cho toàn bộ nhiều nguồn hoặc tự đóng băng mọi query khi nhóm chỉ mới cấu hình flow.

## 3. Giới hạn phải đo được và không che rủi ro

### 3.1. Độ mới khác tuổi job và khác tính đầy đủ

Bài dùng ba thời điểm logic:

```text
EligibleAt  : thay đổi nguồn đã đủ điều kiện theo hợp đồng
Cutoff      : mốc tập nguồn dùng cho phiên đối chiếu
PublishedAt : phiên đã qua cổng và được người dùng đọc
Latency     : PublishedAt - EligibleAt, với thay đổi thuộc phiên
```

`EligibleAt` phải ánh xạ được sang bằng chứng nguồn đáng tin cậy. Không mặc định một field LastChangedAt có độ chính xác, múi giờ và ý nghĩa commit phù hợp. Nếu chưa có, hợp đồng phải ghi cách đo thay thế và giới hạn của phép đo.

- Job chạy lúc 16:25 không chứng minh dữ liệu tới 16:25.
- Không có thay đổi mới không có nghĩa là hệ thống đã ngừng hoạt động; cần tín hiệu bắt kịp nguồn hoặc đối soát phù hợp.
- `MAX(ChangedAt)` trong những dòng đã tải không chứng minh không còn dòng chưa tải.
- Độ trễ nhỏ không bù được một dòng bị mất.
- Tổng không đổi giữa hai snapshot không chứng minh chúng cùng tập khóa.

Với yêu cầu “300 giây”, cần nói đó là giới hạn cho từng thay đổi, percentile hay chỉ lịch chạy. Nếu dùng percentile, ghi cửa sổ đo, tập mẫu, cách xử lý outage và tỷ lệ ngoại lệ. Không dùng một ca tốt để tuyên bố đạt SLA cả tháng.

### 3.2. Giới hạn khối lượng là phạm vi chứng nhận, không phải con số quảng cáo

Ví dụ nhóm đề xuất thử R1 ở 200.000 dòng hiện trạng và burst 1.000 thay đổi/phút trong năm phút. Đây là **ngưỡng cần thử của dự án**, không phải giới hạn sản phẩm SAP hoặc kết quả đã đo.

Hồ sơ chỉ được ghi “đã kiểm chứng tới mức này” sau khi giữ được:

- bộ dữ liệu và mức phân bố đại diện;
- initial duration, thời gian bắt kịp và số lỗi;
- mức tải nguồn được bên vận hành chấp nhận;
- tài nguyên/kiểu space, lịch đồng thời và cấu hình thử;
- bằng chứng không mất, nhân hoặc đảo thứ tự dữ liệu khi tăng tải;
- cơ chế dừng thử khi vượt giới hạn đã duyệt.

Giới hạn còn có thể là số công ty, số trường, khoảng lịch sử, loại thay đổi, độ chính xác, cơ chế xóa hoặc khả năng tái dựng số cũ. Không thu hẹp chỉ bằng một dòng “performance chưa test” ở cuối tài liệu rồi vẫn ký toàn bộ production.

### 3.3. Thời gian giữ trạng thái và khả năng khôi phục

Nguồn, consumer và đích có thể giữ những loại trạng thái khác nhau. Hợp đồng cần ghi thời gian giữ nào được xác minh, ai quản lý và hậu quả khi vượt giới hạn. Không tự đặt “giữ bảy ngày” như mặc định của mọi ODP/CDC hoặc mọi tenant.

Nếu quá thời gian có thể tiếp tục delta, phương án được hỗ trợ có thể cần tạo baseline mới và đối chiếu lại. Tên thao tác restart, reset, pause hoặc stop không được coi là từ đồng nghĩa. SAP mô tả hành vi khác nhau cho pause/resume và stop của replication flow; thủ tục vận hành phải chọn đúng hành động, đúng quyền và phiên bản. [SAP: Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html).

Bài không yêu cầu người học dừng/xóa một subscriber đang chạy. Sản phẩm bàn giao là điều kiện lựa chọn thủ tục và bằng chứng cần có; thao tác thật phải theo runbook được phê duyệt cho tuyến thực.

### 3.4. Quyền và dữ liệu nhạy cảm không được nới khi chuyển tuyến

Tách danh tính đọc nguồn, danh tính ghi/vận hành và danh tính tiêu thụ. Tài khoản kỹ thuật đọc hai công ty không có nghĩa mọi người xem được cả hai. Một phương án tệp cũng cần quyền trên nơi chứa tệp, staging, view và export, không chỉ mật khẩu API.

SAP Datasphere có Data Access Controls cho hạn chế theo dòng trên các object thích hợp. Thiết kế phải bảo vệ đường tiêu thụ đã chọn, đồng thời kiểm soát truy cập vào vùng chưa được bảo vệ; không giả định chỉ tạo DAC là mọi tài khoản kỹ thuật mất quyền raw. [SAP: Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html).

Không ghi credential, token hoặc dữ liệu cá nhân thật trong hợp đồng học tập. Ghi tham chiếu nơi quản lý bí mật, chủ sở hữu và quy trình thay/thu hồi được duyệt.

## 4. Ví dụ hoàn chỉnh: hợp đồng R1 và phương án tệp suy giảm

### 4.1. Bối cảnh và ranh giới của fixture

Dự án giả lập cần phân tích **giá trị thuần có dấu của các dòng theo dõi bán hàng đang thuộc phạm vi**. Dòng có thể thay đổi giá trị trước khi hoàn tất, có điều chỉnh âm và có dòng nháp bị loại khỏi nguồn. Đây là dữ liệu học tập tự thiết kế, **không phải bảng FI, API hay CDS chuẩn SAP**. Hành vi sửa/xóa trong fixture không hướng dẫn sửa/xóa bút toán SAP đã hạch toán.

Hệ nguồn ứng viên là SAP S/4HANA on-premise 2023. Tuyến chính dự kiến dùng một CDS được xác minh phù hợp qua connection được hỗ trợ tới local table trong standard space SAP Datasphere. Chưa có định danh CDS thực trong fixture; tên `EDU_SALES_LINE` chỉ là tên logic. Trước triển khai phải thay bằng object thật, kiểm release/capability, quyền, target và chế độ. Vì thế bài chỉ có thể ký phần toán học/thiết kế fixture, không ký hỗ trợ của một CDS chưa xác định.

Đích phục vụ **hiện trạng tại phiên công bố**, không phải tổng mọi bản ảnh thay đổi. SAC hoặc công cụ phân tích khác chỉ đọc mô hình đã được bảo vệ và gắn PublicationId.

Hợp đồng logic R1:

```yaml
contractId: EXTRACT-R1
contractVersion: 1
state: DRAFT_CANDIDATE
sourceDataset: EDU_SALES_LINE
sourceEnvironment: S4-EDU-ONPREM-2023
scopeVersion: SCOPE-1000-2000-V1
scope:
  companyCodes: ["1000", "2000"]
  measure: SignedNetValue
  currency: EUR
  datasetKind: current_state
  reportingPeriod: "2027-01"
businessKey:
  - SourceSystem
  - CompanyCode
  - DocumentYear
  - DocumentId
  - ItemId
publication:
  mode: validated_version
  onCandidateFailure: keep_previous_version_with_staleness_label
service:
  normalMaxLatencySeconds: 300
  degradedMaxLatencySeconds: 1500
fallback:
  kind: complete_snapshot
  requiresExplicitDegradedMode: true
  appendToPublishedState: forbidden
```

Đoạn YAML là minh họa cấu trúc hợp đồng, không phải cấu hình nhập trực tiếp vào SAP và không chứa thông tin kết nối thật. Khoảng báo cáo ở đây là phạm vi nguồn đã được xác định; cả hai tuyến phải áp cùng điều kiện và giữ các dòng điều chỉnh âm.

Khóa đầy đủ gồm hệ `S4-EDU`, công ty, năm `2027`, mã chứng từ và dòng `010`. Trong bảng rút gọn dưới đây, A01–A08/B01–B06 là bí danh cho các khóa đầy đủ khác nhau. Không sử dụng một mình bí danh này làm khóa triển khai. Hai công ty dùng cùng EUR trong fixture nên được phép cộng measure đã chốt; không suy rộng sang tập có nhiều currency.

### 4.2. Snapshot S0 và phép kiểm soát nền

Cutoff S0 là `2027-01-31T16:00:00Z`. Mọi giá trị ở bảng là EUR, hạt một dòng hiện trạng.

| Bí danh khóa | Công ty | SignedNetValue | Nhóm phân tích | Ghi chú |
|---|---|---:|---|---|
| A01 | 1000 | 1000 | RETAIL | Dòng gốc |
| A02 | 1000 | 400 | RETAIL | Dòng được sửa hợp lệ ở S1 |
| A03 | 1000 | -150 | RETAIL | Điều chỉnh âm hợp lệ |
| A04 | 1000 | 250 | WHOLESALE | Nửa dương của cặp triệt tiêu |
| A05 | 1000 | -250 | WHOLESALE | Nửa âm, vẫn là dòng phải giữ |
| A06 | 1000 | 80 | OTHER | Dòng nháp sẽ không còn trong phạm vi hiện trạng |
| B01 | 2000 | 600 | X | Chỉ đổi nhóm ở S1 |
| B02 | 2000 | -100 | X | Dòng âm |
| B03 | 2000 | 200 | Y | Cặp triệt tiêu thứ hai |
| B04 | 2000 | -200 | Y | Không bỏ chỉ vì tổng cặp bằng 0 |

Số kiểm soát S0:

```text
Công ty 1000: 6 khóa; dương 1730; âm -400; thuần 1330 EUR
Công ty 2000: 4 khóa; dương  800; âm -300; thuần  500 EUR
Toàn phạm vi: 10 khóa; dương 2530; âm -700; thuần 1830 EUR
```

Ngoài tổng, giữ tập khóa và amount theo khóa. Tính riêng số dòng vật lý và số khóa phân biệt; hai đại lượng chỉ bằng nhau khi hiện trạng không có bản trùng.

### 4.3. Chuyển S0 sang S1 bằng đúng ngữ nghĩa

Các thay đổi đủ điều kiện tại `16:10:00Z`:

| Sự kiện logic | Khóa | Thao tác đã chuẩn hóa của bộ thử | Giá trị/kết quả mới | Tác động thuần |
|---|---|---|---|---:|
| E01 | A02 | REPLACE_CURRENT | 450 EUR thay 400 | +50 |
| E02 | A06 | REMOVE_CURRENT | Không còn trong hiện trạng | -80 |
| E03 | A07 | INSERT_CURRENT | -120 EUR, công ty 1000, nhóm RETAIL, tham chiếu A01 | -120 |
| E04 | B01 | REPLACE_CURRENT | 600 EUR, nhóm Y thay X | 0 |
| E05 | B05 | INSERT_CURRENT | 90 EUR, công ty 2000, nhóm X | +90 |

Tên thao tác là lớp chuẩn hóa giả lập, không phải payload ODP, record mode BW hay mã operation của SAP. Khi triển khai phải ánh xạ đúng theo giao diện và mô hình đích thực; không suy từ tên E01 rằng nguồn luôn phân biệt insert/update theo cách này.

S1 có các khóa A01/A02/A03/A04/A05/A07 và B01/B02/B03/B04/B05. Amount các khóa không được nêu thay đổi giữ nguyên từ S0.

```text
Cầu nối: 1830 + 50 - 80 - 120 + 0 + 90 = 1770 EUR
Công ty 1000: 6 khóa, 1180 EUR
Công ty 2000: 5 khóa,  590 EUR
Toàn phạm vi: 11 khóa, dương 2590, âm -820, thuần 1770 EUR
```

Tuyến chính công bố S1 tại `16:12:00Z`, độ trễ các thay đổi S1 là 120 giây theo giả định EligibleAt trên. Điều này đáp ứng ca thử 300 giây, không phải bằng chứng SLA dài hạn.

A07 là dòng âm hợp lệ, không phải lệnh xóa A01. E02 loại A06 khỏi hiện trạng vì hợp đồng nguồn đã mô tả riêng điều đó; không được dùng dấu của amount để quyết định xóa.

### 4.4. S2 không đổi tổng nhưng thay cả tập khóa và giá trị

Tại `16:20:00Z`, bộ thử có bốn thay đổi độc lập với nhau trong cùng phiên S2:

- A02: 450 → 430 EUR, delta -20.
- Thêm A08: +70 EUR ở công ty 1000, nhóm OTHER.
- B02: -100 → -110 EUR, delta -10.
- Thêm B06: -40 EUR ở công ty 2000, nhóm X.

S2 giữ các thay đổi của S1 rồi áp bốn thay đổi này:

```text
Thuần S2 = 1770 - 20 + 70 - 10 - 40 = 1770 EUR
Công ty 1000: 7 khóa, 1230 EUR
Công ty 2000: 6 khóa,  540 EUR
Toàn phạm vi: 13 khóa, dương 2640, âm -870, thuần 1770 EUR
```

Để đối chiếu cả nhóm mà không tự đoán thuộc tính của dòng mới, A07 dùng RETAIL, A08 dùng OTHER và B06 dùng X như đã chốt ở đầu vào. S2 có các số kiểm soát nhóm: công ty 1000 gồm RETAIL `1160`, WHOLESALE `0` và OTHER `70` EUR; công ty 2000 gồm X `-60` và Y `600` EUR. Giữ A04/A05 và B03/B04 dù nhóm tương ứng có thể có đóng góp triệt tiêu; số nhóm đúng không thay tập khóa đúng.

S1 và S2 cùng 1770 EUR nhưng không thể thay thế cho nhau. Nếu báo cáo vẫn ở S1, người dùng U1000 thấy 1180 thay vì 1230, U2000 thấy 590 thay vì 540. Một phép so tổng toàn bộ sẽ bỏ sót cả hai sai lệch bù nhau.

### 4.5. Điều khoản chính và giới hạn đã chốt

| Mục | R1 yêu cầu | Bằng chứng trong bài | Chưa được kết luận |
|---|---|---|---|
| Hiện trạng | Mỗi khóa tối đa một dòng, đúng amount và nhóm ở snapshot | S0/S1/S2 đủ dữ kiện tính lại | Nguồn thật đã phát đủ mọi thay đổi |
| Độ mới thường | Từng thay đổi đủ điều kiện ≤300 giây | Ca S1 là 120 giây | Đạt ở tải lớn hoặc trong cả tháng |
| Initial/delta | Baseline đủ rồi cập nhật theo ngữ nghĩa đã xác minh | Bộ thử logic bắt các lỗi replay | CDS/connection thực hỗ trợ mode nào |
| Quyền | U1000 chỉ công ty 1000; U2000 chỉ 2000 | Có số và khóa kỳ vọng theo người dùng | Chỉ tạo filter là đã có bảo mật |
| Giới hạn tải | Ngân sách thử 200.000 dòng, burst đã nêu ở mục 3 | Chưa có chạy tải trong bài | Chứng nhận năng lực production |
| Snapshot cũ | S1 mở lại vẫn 11 khóa/1770 với giá trị từng khóa của S1 | Có manifest logic phiên | Timestamp đơn lẻ đủ tái tạo dữ liệu đã mất |
| Phương án tệp | Full snapshot cùng phạm vi, được phê duyệt suy giảm | F2 phải tái hiện S2 | Mọi tệp export đều đủ điều kiện thay thế |

### 4.6. Các quyết định thiết kế và lý do

1. **Giữ hiện trạng và log ở hai ý nghĩa khác nhau.** Nếu cộng mọi bản ảnh, chỉ đổi nhóm B01 cũng có thể thêm 600 EUR sai. Log dùng điều tra; hiện trạng dùng measure của R1.
2. **Giữ số kiểm soát theo công ty và theo dấu.** S1/S2 cùng tổng; cặp A04/A05 triệt tiêu. Chỉ kiểm net không bắt được thiếu dòng hoặc sai phạm vi.
3. **Công bố theo phiên đã qua cổng.** Một F2 lỗi không được làm người xem thấy nửa S2 trộn với S1. Phiên cũ còn được đọc nhưng phải ghi rõ mốc và trạng thái chậm.
4. **Cho phép suy giảm có giới hạn thay vì giả vờ giữ SLA.** Tệp dự phòng có thể đủ và đúng nhưng chậm hơn. Hợp đồng phải đổi nhãn dịch vụ, được chủ yêu cầu phê duyệt và có thời hạn xem xét lại.
5. **Đổi tuyến ở biên phiên, không cộng hai tuyến.** Cùng một chứng từ từ RF và tệp không phải hai giao dịch; thêm SourceRoute vào khóa nghiệp vụ sẽ che trùng thay vì giải quyết nó.

## 5. Phương án thay thế phải qua cổng riêng

### 5.1. Chọn một phương án có thể đáp ứng cùng câu hỏi

Hợp đồng R1 khảo sát ba nhánh:

| Nhánh | Có thể dùng cho điều gì | Điều kiện bắt buộc | Không được hứa |
|---|---|---|---|
| P — Tuyến chính replication | Hiện trạng có cập nhật theo tổ hợp được hỗ trợ | Xác minh object, mode, key, delete/phạm vi và quyền | Mọi CDS đều có cùng delta |
| F — Full snapshot bằng tệp | Phiên hiện trạng định kỳ ở chế độ suy giảm | Export đầy đủ/nhất quán, schema, manifest, quyền và công bố sau kiểm tra | Tự có độ mới năm phút hoặc giữ được lịch sử mọi sự kiện |
| Q — Đọc API/OData | Chỉ là ứng viên cho cùng phạm vi | Kiểm pagination, consistency, giới hạn, quyền và khả năng của connection cụ thể | Có OData tức có replication flow/delta tương đương P |

Tài liệu SAP phân biệt khả năng của từng connection. Trong ma trận đã đối chiếu, Generic OData không được liệt kê như một nguồn/đích replication flow; các khả năng remote table hoặc data flow phải được đánh giá theo tài liệu tương ứng. Không lấy một endpoint OData đọc được để suy ra nó có thể thay trực tiếp tuyến replication đang thiết kế. [SAP: Connection Types Delivered by SAP](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/94562426f30c475286f50a1e2b45e743.html?locale=en-US&version=LATEST).

Nếu F không có snapshot đầy đủ, không phát hiện được dòng biến mất và không có delta đáng tin, kết luận là **chưa có fallback tương đương**, không phải “tạm dùng upsert rồi sửa sau”. Có thể chấp nhận sản phẩm khác, chẳng hạn báo cáo thủ công chậm hơn, nhưng phải viết một hợp đồng/nhãn phạm vi khác, không giữ tên R1 như thể không có thay đổi.

### 5.2. Điều kiện vào chế độ suy giảm

Trong tình huống, tuyến P không cung cấp được phiên S2 đúng thời hạn. Chủ dữ liệu và người phụ trách báo cáo đã phê duyệt cơ chế suy giảm trong kế hoạch sự cố; người vận hành không tự nới SLA.

Trước khi chuyển F, phải có:

- định danh sự cố và tuyến bị ảnh hưởng;
- phiên cuối đã công bố, ở đây S1, không chỉ thời điểm job cuối;
- cutoff của ứng viên F2 và bằng chứng export đủ cùng phạm vi;
- đánh giá dữ liệu ngoài khoảng đồng bộ, delete và cập nhật của khóa cũ;
- danh tính/quyền của F tương ứng P;
- tiêu chí chấp nhận suy giảm tối đa 1500 giây và cách cảnh báo;
- người cho phép công bố, thời hạn xem xét lại và điều kiện trở về P.

Trong bài, F tạo snapshot cho cutoff S2 `16:20:00Z`, hoàn tất export lúc `16:24:00Z`, kiểm tra xong và công bố lúc `16:26:00Z`. Các thay đổi S2 có EligibleAt `16:20:00Z`, nên latency là **360 giây**: không đạt mức thường 300 giây nhưng nằm trong mức suy giảm 1500 giây. Phải ghi DEGRADED cùng mốc S2; không sửa EligibleAt thành thời điểm tải tệp để khiến latency còn hai phút.

Lịch snapshot 15 phút, export tối đa bốn phút và kiểm tra/công bố tối đa hai phút tạo ngân sách xấu nhất 21 phút cho thay đổi vừa lỡ mốc snapshot, nếu mọi giả định ấy được chứng minh. Nó phù hợp trần suy giảm 25 phút của R1 nhưng không phù hợp trần thường năm phút. Không coi ngân sách tính toán này là kết quả đo runtime.

### 5.3. Manifest và kiểm soát đầy đủ của F2

```text
SnapshotId: F2-S2
ScopeVersion: SCOPE-1000-2000-V1
DatasetKind: COMPLETE_CURRENT_STATE
Cutoff: 2027-01-31T16:20:00Z
SchemaVersion: R1-SCHEMA-1
ExpectedPhysicalRows: 13
ExpectedDistinctBusinessKeys: 13
ExpectedCurrency: EUR
ExpectedPositive: 2640.00
ExpectedNegative: -870.00
ExpectedNet: 1770.00
ExpectedCompany1000: 7 keys / 1230.00 EUR
ExpectedCompany2000: 6 keys / 540.00 EUR
```

Manifest thực còn cần danh sách file, kích thước/checksum, nơi phát hành có thẩm quyền và quy tắc mã hóa/kiểu dữ liệu. Bài không cung cấp checksum giả. Khi thử thật, tính từ đúng bytes đã nhận và so với manifest do phía xuất tin cậy phát hành. Một checksum đúng chỉ chứng minh nội dung tệp không đổi so với giá trị đã biết; không chứng minh phía xuất đã chọn đủ chứng từ.

Nếu dùng cloud storage làm nguồn replication flow theo tài liệu nguồn tệp đã dẫn, các object của flow dùng **Initial Only**; không gọi lịch đọc lại snapshot là CDC của nguồn. SAP còn yêu cầu giữ cấu trúc thư mục và nội dung file ổn định trong initial load. Vì vậy không ghi đè file đang được đọc; cách đóng gói snapshot bất biến và công bố sau kiểm tra phải phù hợp tuyến đã chọn. [SAP: Cloud Storage Provider Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/4d481a2c620f4b52ba65b360299d7719.html?locale=en-US).

Thư mục có 13 dòng không có nghĩa đó là 13 khóa. Cần kiểm trùng khóa đầy đủ, null bắt buộc, precision/scale, số dòng theo phạm vi và đối chiếu khóa với benchmark S2. Nếu snapshot được chia nhiều file/trang, phải có bằng chứng chúng cùng cutoff; việc tải hết mọi trang ở các thời điểm khác nhau không tự tạo snapshot nhất quán.

### 5.4. Trình tự chuyển tuyến an toàn về mặt dữ liệu

```mermaid
flowchart TD
    A["Phát hiện tuyến chính không đáp ứng"] --> B["Giữ phiên công bố S1 và ghi sự cố"]
    B --> C["Xác minh quyền vào chế độ suy giảm"]
    C --> D["Nhận F2 bất biến cùng scope và cutoff"]
    D --> E["Kiểm schema và manifest"]
    E --> F["Đối chiếu khóa amount nhóm quyền"]
    F --> G{"Đủ mọi cổng?"}
    G -->|"Không"| H["Chặn F2 và giữ S1 có nhãn chậm"]
    G -->|"Có"| I["Công bố S2 từ F2 ở chế độ DEGRADED"]
    I --> J["Khôi phục tuyến chính theo runbook được duyệt"]
    J --> K["Chứng minh bắt kịp cùng biên và không trùng"]
    K --> L["Chuyển về NORMAL với phiên mới được kiểm chứng"]
```

Đây là sơ đồ quyết định dữ liệu, không phải một chuỗi nút SAP tự có. Việc giữ phiên, tạo staging, chuyển view hoặc publication pointer phải được thiết kế và cấp quyền trong môi trường triển khai.

Không xóa mù bảng đang được dùng và không thêm SourceRoute vào khóa để giữ cả hai bản. Nếu hai tuyến cùng chạy, chỉ một tuyến được quyền công bố cho phạm vi ở mỗi biên phiên; vùng kiểm chứng có thể giữ kết quả song song nhưng người dùng không được SUM cả hai.

### 5.5. Trở lại tuyến chính không chỉ là “flow xanh”

Trước khi về NORMAL:

1. Xác định trạng thái P còn có thể tiếp tục theo thủ tục được hỗ trợ hay cần baseline mới.
2. Chọn cùng một cutoff/điểm đối chiếu với F; không so S1 của P với S2 của F rồi ép khớp.
3. So tập khóa, amount, nhóm, delete/phạm vi và quyền ở điểm đó.
4. Chứng minh các thay đổi sau điểm đối chiếu không bị hở hoặc áp hai lần.
5. Kiểm chứng lại tiêu chí độ mới thường bằng quan sát phù hợp.
6. Ghi phiên công bố, tuyến chủ động, người duyệt và lưu dấu lịch sử chuyển tuyến.

Nếu P khôi phục chỉ có S1 và F đang công bố S2, cùng net 1770 vẫn chưa được chuyển. P phải bắt kịp A02/A08/B02/B06 và mọi thay đổi tiếp theo theo đúng hợp đồng. Nếu không còn bằng chứng continuity, giữ trạng thái HOLD cho việc về NORMAL và thực hiện thủ tục được hỗ trợ đã duyệt, không giả định mất trạng thái chỉ cần tăng lookback.

## 6. Bộ nghiệm thu và sản phẩm bàn giao

### 6.1. Ma trận ca độc lập

Mỗi ca bên dưới bắt đầu từ đầu vào được ghi trong chính hàng, không cộng lỗi của hàng trước sang hàng sau.

| Ca | Điều kiện và thao tác | Kết quả mong đợi | Điều phải kết luận |
|---|---|---|---|
| T01 | Initial S0 | 10 dòng/10 khóa; 1830 EUR; đủ hai công ty | PASS dữ liệu S0 nếu tập khóa/amount cũng đúng |
| T02 | S0 áp E01–E05 đúng | 11 khóa; 1770; A06 vắng, A02=450, B01 nhóm Y | Không chỉ so tổng |
| T03 | S0 append bốn bản ảnh E01/E03/E04/E05, bỏ E02 | 14 dòng, 12 khóa phân biệt, 2850 EUR | FAIL mô hình hiện trạng |
| T04 | S0 upsert đủ S1 nhưng không loại A06 | 12 khóa; 1850 EUR | FAIL dòng không còn thuộc hiện trạng |
| T05 | Sau khi có S1, áp lại cùng thay đổi theo cơ chế replay đã chốt | Vẫn 11 khóa/1770, không đổi amount | PASS tính lặp lại của bộ thử; kiểm thêm cơ chế nguồn thực |
| T06 | Full S1 được append vào S0 | 21 dòng, 12 khóa phân biệt, 3600 EUR | FAIL vì cộng hai phiên |
| T07 | Full S1 thiếu A04/A05 | 9 khóa, dương 2340/âm -570, net vẫn 1770 | FAIL tính đầy đủ dù đúng net |
| T08 | S1 coi A07 âm là xóa A01 nhưng vẫn giữ A07 | 10 khóa; 770 EUR | FAIL ngữ nghĩa điều chỉnh |
| T09 | So P ở S1 với F ở S2 chỉ bằng net | Cả hai 1770 nhưng 11 khác 13 khóa | HOLD chuyển tuyến cho tới cùng biên đúng |
| T10 | F2 đúng S2 và quyền U1000 | 7 khóa công ty 1000, 1230 EUR | PASS phạm vi U1000, không được trả tổng 1770 |
| T11 | F2 đúng S2 và quyền U2000 | 6 khóa công ty 2000, 540 EUR | PASS phạm vi U2000 |
| T12 | F2 thiếu Currency của A02 | Lỗi cột bắt buộc, không công bố F2 | Giữ S1 và nhãn chậm theo hợp đồng |
| T13 | F2 đủ dữ liệu nhưng PublishedAt=16:26 cho thay đổi S2 16:20 | 360 giây | FAIL mức thường, PASS trần suy giảm nếu được phê duyệt |
| T14 | Nạp F2 hai lần vào vùng hiện trạng bằng thủ tục đã duyệt | Vẫn 13 khóa/1770; cùng giá trị từng khóa | Không tạo 26 dòng/3540 |
| T15 | Khóa mới trùng DocumentId ở công ty khác | Khóa đầy đủ không xung đột | FAIL nếu chỉ dùng số chứng từ |
| T16 | Mở lại publication S1 sau khi S2 đã công bố | Vẫn đúng 11 khóa và amount của S1 | Không dùng dữ liệu S2 gắn nhãn S1 |
| T17 | Nguồn thật không có bằng chứng mode yêu cầu | HOLD triển khai dù fixture đúng | Không cấp ngoại lệ bằng preview |
| T18 | Về P sau sự cố nhưng chưa chứng minh khoảng thay đổi bị gián đoạn | HOLD về NORMAL | Không xóa trạng thái hoặc ép số để chuyển |

T03 không bao gồm việc xử lý delete sau đó; T04 là một ca khác. T05 giả định bộ thử có cơ chế nhận biết/áp dụng replay phù hợp; nó không chứng minh một API nguồn tự có exactly-once. Với log sự kiện, replay có thể để lại nhiều bản ghi vật lý hợp lệ ở log, nhưng hiện trạng phục vụ R1 vẫn phải đúng.

### 6.2. Hồ sơ nghiệm thu đầu-cuối đã điền cho fixture

| Cổng | Given — đầu vào | When — hành động | Then — đầu ra và quyết định mẫu |
|---|---|---|---|
| G1 | Contract R1, source logic, target hiện trạng | Rà scope, khóa, version và bằng chứng hỗ trợ | PASS mô tả fixture; HOLD object/mode thực tới khi có bằng chứng môi trường |
| G2 | S0 mười khóa đã nêu | Tạo ứng viên baseline và tính độc lập | 1830 EUR, 2530/-700, đúng từng khóa: PASS dữ liệu mẫu |
| G3 | E01–E05 và baseline S0 | Áp cập nhật hiện trạng rồi replay ca riêng | S1 11 khóa/1770, A02=450, A06 vắng, B01=Y; replay không nhân: PASS mẫu |
| G4 | S2 và F2 có manifest đầy đủ | Đối chiếu khóa/amount/nhóm theo cutoff S2 | 13 khóa/1770, hai subtotal 1230/540: PASS nội dung F2 giả lập |
| G5 | F2 PublishedAt 16:26, EligibleAt 16:20 | Tính độ trễ và kiểm phê duyệt sự cố | 360 giây: chỉ PASS chế độ suy giảm R1, không ký NORMAL |
| G6 | U1000/U2000 cùng publication S2 | Đọc/export qua đường được bảo vệ | 7/1230 và 6/540, không raw ngoài quyền: kỳ vọng bắt buộc, chờ quan sát runtime thật |
| G7 | F2 có một currency thiếu trong ca riêng | Yêu cầu công bố | Chặn F2; vẫn S1 11 khóa/1770 và nhãn chậm, không ghi PASS đầy đủ |
| G8 | P chỉ có S1 sau khôi phục | Yêu cầu về NORMAL | HOLD vì chưa cùng biên; chỉ xét lại sau đối chiếu/catch-up và đo độ mới |

Các quan sát và quyết định trong bảng là kết quả của tình huống học tập, không phải tuyên bố đã chạy SAP. Khi thực hành trong hệ thống thật, thay quan sát mẫu bằng bằng chứng thực và định danh chính xác; không chép nhãn PASS có sẵn.

Hai lần thử lại sau đây nối về đúng lỗi của G7/G8; chúng không cộng thêm giao dịch và không thay kết luận production còn HOLD:

| Retest | Đầu vào và thay đổi đã kiểm soát | Quan sát giả lập có thể đối chiếu | Kết luận có phạm vi |
|---|---|---|---|
| G7-R, nối G7 | Bên xuất sửa dữ kiện currency tại nơi có thẩm quyền và phát hành ứng viên bất biến F2-R cho cùng S2; không sửa lén bytes F2 đang được đọc | F2-R đủ 13 khóa, EUR từng dòng, dương 2640/âm -870, net 1770; công ty 1000/2000 là 1230/540; nhóm khớp mục 4.4 | PASS dữ liệu mẫu sau sửa; giữ bằng chứng F2 lỗi, bản phát hành mới và chấp thuận DEGRADED. Checksum phải tính thật khi thử, không dùng giá trị giả. |
| G8-R, nối G8 | P bắt kịp cùng biên S2 theo thủ tục phục hồi đã được duyệt; giả định retest này chưa có thay đổi sau S2 | P có A02=430, B02=-110, A08=70, B06=-40; A06 vắng; đủ 13 khóa/1770 và các nhóm như F2-R, không append hai tuyến | PASS đối chiếu cùng biên của fixture. Vẫn HOLD chuyển NORMAL cho tới khi có bằng chứng continuity sau biên, quyền và độ mới thường; không dùng tổng khớp để bỏ các cổng đó. |

Người kiểm thử ký phần dữ liệu của retest; người vận hành xác nhận thủ tục và continuity; chủ báo cáo quyết định trạng thái dịch vụ trong phạm vi đã duyệt. Những vai trò này là phân công của tình huống, không phải role hay chữ ký SAP có sẵn. Độ trễ 360 giây của S2 không đổi thành đạt 300 giây chỉ vì P đã bắt kịp sau đó.

### 6.3. Một bộ bàn giao có thể sử dụng được

Sản phẩm `EXTRACT-R1-V1` gồm:

1. Hợp đồng có phạm vi, version và danh mục điều kiện mở.
2. Mapping từ trường logic sang nguồn/đích thật, kèm hạt và khóa.
3. Bằng chứng hỗ trợ của source–release–interface–target–load mode.
4. Đầu vào S0/S1/S2, tập khóa/amount kỳ vọng và kết quả từng ca.
5. Hồ sơ quyền nguồn, staging, mô hình tiêu thụ và export, không kèm bí mật.
6. Quy trình gián đoạn/chuyển tuyến/về tuyến chính có điều kiện, quyền duyệt và điểm dừng.
7. Sổ các giới hạn: tải chưa đo, history chưa thử, retention chưa xác minh và loại thay đổi chưa được chứng nhận.
8. Phiếu quyết định ghi phần PASS, FAIL/HOLD, người chịu trách nhiệm và bước thử tiếp.

Mẫu kết luận phù hợp:

> Fixture R1 chứng minh phép tính hiện trạng và fallback đầy đủ ở S0–S2, gồm replay, dòng âm, dòng ra khỏi hiện trạng và phạm vi hai công ty. F2 tại 16:26 chỉ đáp ứng chế độ suy giảm đã định nghĩa. Chưa phê duyệt production vì còn phải xác minh object/tuyến thực, continuity, quyền runtime, giữ phiên và tải. Không được mô tả đây là hỗ trợ cho mọi CDS hoặc mọi phương án tệp.

Khi schema, filter, khóa, release hoặc loại tuyến thay đổi, đánh giá lại các cổng bị ảnh hưởng và phát version mới. Không tái sử dụng chữ ký cũ cho một phạm vi lớn hơn mà không xem tác động.

## Lỗi thường gặp và cách sửa

| Sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “SAP sang Datasphere, có delta” | Thiếu tổ hợp nguồn/đích và khả năng object | Ghi edition/release, interface, source object, target/space, load type và bằng chứng |
| Dùng preview thay nghiệm thu | Preview có thể chỉ là mẫu nhỏ, không thử cập nhật hay phục hồi | Chạy bộ initial/change/replay đúng phạm vi đã duyệt và lưu số kiểm soát |
| Chỉ lưu tổng net | Cặp triệt tiêu hoặc sai giữa công ty bị che | So khóa, amount theo khóa, count vật lý/phân biệt, tổng theo dấu và nhóm |
| Append mọi bản ảnh | Đổi amount hoặc đổi text tạo tiền mới | Tách log khỏi hiện trạng, xác minh mapping operation và khóa |
| Full snapshot chỉ upsert | Dòng cũ như A06 còn treo | Chốt semantics đầy đủ và thủ tục thay/đối soát phạm vi có kiểm soát |
| Fallback là file ai đó gửi | Không có thẩm quyền nguồn, cutoff hoặc completeness | Yêu cầu quy trình export được duyệt, manifest và quyền; nếu thiếu thì HOLD |
| Đổi nhãn dữ liệu cũ thành mới | Job mới không chứng minh tập mới | Giữ PublicationId/Cutoff/PublishedAt thật và trạng thái chậm |
| F2 đủ nhưng chậm vẫn ghi NORMAL | Vi phạm SLA bị giấu bằng công thức thời gian khác | Đo cùng EligibleAt; chỉ công bố suy giảm nếu đã được phép |
| Cho cả hai tuyến cùng công bố | Một chứng từ bị đếm hai lần | Chốt tuyến chủ động theo phạm vi/biên; giữ tuyến còn lại ở vùng kiểm chứng |
| Về P chỉ vì monitor xanh | P có thể đang S1 trong khi F là S2 | Đối chiếu cùng cutoff và chứng minh không hở/nhân khoảng chuyển |
| Thu nhận rộng để lọc ở màn hình | Raw/export còn có thể lộ ngoài quyền | Chốt scope thu nhận cần thiết và kiểm mọi đường đọc được phép |
| Ký dựa trên số tải dự kiến | Chưa có benchmark hoặc chưa thử nguồn bị ảnh hưởng | Tách yêu cầu khỏi kết quả đo, ghi HOLD phần năng lực |
| Reset trạng thái để chữa chậm | Có thể mất continuity hoặc tạo tải lại không đúng | Dùng runbook được hỗ trợ, có quyền và cổng đối chiếu sau phục hồi |
| Thiếu một cột thì tự gán mặc định | Số hợp lệ giả che mất provenance | Phân loại cột bắt buộc, chặn ứng viên lỗi và sửa tại lớp có thẩm quyền |

## Bài thực hành

Các bài độc lập, dùng fixture ở mục 4 trừ khi đề nói khác. Giữ EUR và khóa đầy đủ; không sửa dữ liệu nguồn để làm báo cáo khớp.

### Bài 1. Phát hiện hợp đồng chưa đủ

Một đề xuất ghi: “Nguồn S/4HANA, destination Datasphere, chạy delta năm phút. Khi lỗi thì dùng API hoặc CSV. Đúng tổng là đạt.”

1. Chỉ ra ít nhất tám điều khoản thiếu hoặc mơ hồ.
2. Phân loại điều nào cần bằng chứng sản phẩm, điều nào cần quan sát runtime và điều nào cần quyết định nghiệp vụ.
3. Viết một kết luận HOLD có bước tiếp theo, không chỉ ghi “cần làm rõ”.

### Bài 2. So hai cách nạp S1

Một run bắt đầu từ S0 rồi append bốn bản ảnh E01/E03/E04/E05 và bỏ E02. Một run khác upsert full S1 nhưng không loại dòng cũ A06.

1. Tính tổng, số dòng vật lý và số khóa phân biệt của run thứ nhất.
2. Tính trạng thái sai của run thứ hai.
3. Nêu tập đúng S1 phải có và vì sao chỉ xóa bớt một dòng trùng chưa đủ chữa cả hai ca.

### Bài 3. Fallback đúng tổng nhưng thiếu dòng

Một tệp tự nhận full S1 thiếu riêng A04/A05, các dòng khác đúng S1.

1. Tính count, tổng dương, tổng âm và net.
2. Viết tiêu chí Given–When–Then bắt lỗi mà net không bắt được.
3. Nếu checksum khớp manifest của chính tệp thiếu đó, tệp đã được chứng nhận đầy đủ chưa? Cần thêm bằng chứng gì?

### Bài 4. Quyết định chuyển F2

P đang công bố S1. F2 đầy đủ S2, được công bố lúc 16:26; các thay đổi S2 đủ điều kiện lúc 16:20. Chủ yêu cầu đã phê duyệt chế độ suy giảm 1500 giây trong sự cố này; mức thường là 300 giây.

1. Tính độ trễ và kết luận về NORMAL/DEGRADED.
2. So subtotal và count S1/S2 của từng công ty.
3. Viết nhãn báo cáo trung thực và điều kiện chưa được về P.

### Bài 5. Quyền không đổi khi đổi tuyến

F2 chứa đủ S2 ở vùng kỹ thuật. U1000 chỉ được xem công ty 1000, U2000 chỉ công ty 2000. Một người đề xuất hiển thị tổng 1770 cho mọi người rồi giấu dòng ngoài quyền.

1. Tính khóa/count và tổng đúng của từng người.
2. Giải thích vì sao đề xuất không đáp ứng contract đã cho.
3. Viết một tiêu chí nghiệm thu export và một tiêu chí truy cập vùng kỹ thuật, chỉ bằng dữ liệu giả lập/quyền kiểm thử được duyệt.

### Bài 6. Chữ ký có phạm vi

Fixture đã qua các ca dữ liệu. Chưa có mã CDS thực, chưa kiểm quyền runtime và chưa đo 200.000 dòng. Người phụ trách đề nghị ký “hệ thống sẵn sàng production, có fallback tự động”.

1. Viết lại kết luận thành phần đã PASS và phần HOLD.
2. Nêu tối thiểu bốn điều kiện trước production.
3. Nếu đổi filter công ty từ 1000/2000 sang thêm 3000, chữ ký dữ liệu cũ có tự bao phủ không? Nêu các cổng cần xem lại.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** Thiếu edition/release, object và intended use, interface/connection, target/space, hạt/khóa, measure/currency/dấu, filter/thời gian, semantics update/delete, điểm công bố, cách đo năm phút, quyền, completeness của API/CSV, continuity/replay và người duyệt suy giảm. Bằng chứng SAP phục vụ support/prerequisite; runtime phục vụ đủ/đúng dòng, quyền, độ trễ và tải; nghiệp vụ quyết định phạm vi, measure và mức suy giảm được phép. Kết luận mẫu: “HOLD triển khai R1. Nhóm tích hợp xác định object–connection–mode và nguồn bằng chứng; chủ dữ liệu chốt scope/khóa/dấu; nhóm thử chạy initial/change/replay và quyền; chủ báo cáo phê duyệt hoặc bác bỏ fallback có độ mới khác. Chưa dùng preview/tổng net thay các cổng này.”

**Bài 2.** Run append: `1830 + 450 - 120 + 600 + 90 = 2850 EUR`, 14 dòng vật lý, 12 khóa phân biệt. Nó giữ A02 cũ/mới và B01 cũ/mới, thêm A07/B05 nhưng vẫn giữ A06. Run upsert full không loại A06 có 12 khóa và `1770+80=1850 EUR`. S1 đúng có 11 khóa: A01/A02/A03/A04/A05/A07 và B01/B02/B03/B04/B05; A02=450, B01 nhóm Y, A06 vắng. Hai lỗi là mô hình áp ảnh và xử lý phạm vi, không được chữa bằng xóa một dòng tùy ý hoặc bù tiền.

**Bài 3.** Có 9 khóa; dương `2590-250=2340`, âm `-820-(-250)=-570`, net vẫn 1770. GWT: Given full S1 yêu cầu 11 khóa, When kiểm manifest và đối chiếu tập, Then phải có A04/A05 cùng mọi khóa S1, count 11 và dấu 2590/-820; nếu thiếu thì FAIL dù net khớp. Checksum khớp chỉ cho biết đã nhận đúng bytes được mô tả; cần bằng chứng phía export chọn đủ cùng scope/cutoff và benchmark hoặc đối soát có thẩm quyền, không dùng manifest sai tự xác nhận cho chính nó.

**Bài 4.** Latency `6×60=360 giây`; không đạt NORMAL, có thể đạt trần DEGRADED của sự cố đã duyệt. U1000: S1 6 khóa/1180, S2 7 khóa/1230; U2000: S1 5 khóa/590, S2 6 khóa/540. Nhãn mẫu: “Phiên S2, dữ liệu tới 16:20 UTC, công bố 16:26 UTC; đang dùng snapshot dự phòng ở chế độ suy giảm. Chưa áp mức dịch vụ thông thường.” Chưa về P khi P vẫn ở S1 dù cùng net; cần cùng biên, đủ khóa/amount/nhóm, continuity và đo lại tiêu chí thường.

**Bài 5.** U1000 nhận A01/A02/A03/A04/A05/A07/A08, 7 khóa, 1230 EUR. U2000 nhận B01–B06, 6 khóa, 540 EUR. Tổng 1770 bao gồm công ty ngoài scope người dùng; contract không có ngoại lệ công bố tổng chung. GWT export: Given U1000 và publication S2, When export qua đường hợp lệ, Then chỉ bảy khóa công ty 1000, đúng amount/currency, tổng 1230, không B01–B06. Với vùng kỹ thuật, dùng danh tính kiểm thử không được cấp raw: yêu cầu đọc object thử phải bị từ chối theo thiết kế, không trả khóa hoặc tổng ngoài quyền; tách lỗi dịch vụ với từ chối quyền. Không dùng thử credential trái phép hoặc thêm quyền để làm ca qua.

**Bài 6.** PASS phần tính toán và bộ ca fixture R1; HOLD hỗ trợ object/tuyến thực, quyền runtime, độ mới/năng lực, công bố/khôi phục và tự động chuyển tuyến. Trước production cần object/prerequisite được xác minh; chạy initial/change/replay trên môi trường thử; quyền mọi đường đọc; benchmark/độ mới; kiểm thử fallback và runbook có phê duyệt; chứng minh giữ phiên và continuity. Thêm 3000 là scope version mới: xem support/object nếu bị ảnh hưởng, quyền, keys/currency/measure, tải, filter entry/exit, baseline/history, fallback manifest và mọi cổng dữ liệu theo phạm vi mới. Không tự kế thừa chữ ký cho dữ liệu chưa thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tài liệu hỗ trợ load type không thay cho nghiệm thu một CDS cụ thể?
2. Trong fixture, tại sao S1 và S2 cùng net nhưng không được dùng để chứng minh hai tuyến đã khớp?
3. Khi một full snapshot chỉ upsert, loại thay đổi nào có thể không được phản ánh?
4. Fallback đầy đủ nhưng chậm hơn có được ghi NORMAL không?
5. Phân biệt checksum, tính đầy đủ nghiệp vụ và tính đúng quyền.
6. Khi trạng thái delta không còn đủ để chứng minh continuity, điều gì cần xảy ra trước khi công bố tiếp?
7. Một báo cáo ở phiên cũ nhưng ghi rõ mốc/chậm khác gì báo cáo thiếu một phần phiên mới nhưng ghi “cập nhật”? 

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Hỗ trợ phải gắn tổ hợp nguồn/release/interface/target/mode và prerequisite. Object cụ thể còn cần xác minh phát hiện được, quyền, khóa và các thay đổi thực qua đúng tuyến.
2. S1 có 11 khóa, S2 13; A02/B02 khác amount, A08/B06 mới; subtotal công ty thay +50/-50. Net che mất khác tập và giá trị.
3. Dòng đã biến mất khỏi snapshot, như A06; nó tiếp tục tồn tại nếu không có thủ tục thay/đối soát phạm vi đúng. Không được coi mọi thiếu dòng là delete khi chưa chứng minh snapshot đầy đủ.
4. Không. Phải so cùng định nghĩa độ trễ; chỉ công bố suy giảm trong phạm vi đã được duyệt, ghi đúng cutoff, publication và giới hạn.
5. Checksum kiểm tính toàn vẹn bytes so với giá trị tin cậy; completeness chứng minh đủ tập nghiệp vụ/cutoff; quyền chứng minh mỗi danh tính chỉ đọc phạm vi cho phép. Không phép kiểm nào tự thay hai phép còn lại.
6. Đánh giá thủ tục phục hồi được hỗ trợ và được phê duyệt, có thể cần baseline mới; đối chiếu cùng điểm và chứng minh không hở/nhân thay đổi trước khi mở cổng. Không reset mù hoặc dựa vào tổng để bỏ qua khoảng không rõ.
7. Phiên cũ nguyên vẹn vẫn có nghĩa và có thể truy vết nếu người đọc được cảnh báo. Nửa phiên mới có thể cộng sai nhưng tạo cảm giác đầy đủ; không được công bố như chỉ tiêu chính thức đạt hợp đồng.

</details>

## Checklist nghiệm thu hợp đồng

- [ ] Nguồn, edition/release, object, interface, connection, target và consumer được định danh.
- [ ] Khả năng load type và prerequisite được kiểm theo đúng tổ hợp và phiên bản.
- [ ] Hạt dữ liệu, khóa đầy đủ và mô hình hiện trạng/log/snapshot không bị lẫn.
- [ ] Measure, dấu, currency, phạm vi và vai trò thời gian đã được chốt.
- [ ] Có quy tắc cho update, dòng âm, delete và dòng đi vào/ra bộ lọc.
- [ ] Độ mới có điểm đầu/cuối và không bị thay bằng giờ chạy job.
- [ ] Có số kiểm soát theo khóa, dấu, nhóm và quyền, không chỉ tổng ròng.
- [ ] Công bố ứng viên lỗi không làm hỏng hoặc trộn phiên đã được chứng nhận.
- [ ] Giới hạn khối lượng, lịch sử và thời gian giữ trạng thái phân biệt yêu cầu với kết quả đo.
- [ ] Fallback có cùng scope/ngữ nghĩa hoặc được công bố thành sản phẩm khác rõ tên.
- [ ] Điều kiện vào/ra suy giảm, người duyệt và mức dịch vụ được ghi cụ thể.
- [ ] Hai tuyến không cộng lặp chứng từ hoặc tự nới quyền khi chuyển.
- [ ] Runbook phục hồi có cổng continuity và không dùng reset/xóa mù để chữa số.
- [ ] Mọi kết luận PASS/FAIL/HOLD có phạm vi, quan sát và bằng chứng tương ứng.
- [ ] Có người xử lý từng điều kiện mở; thay scope/schema/release được đánh giá phiên bản lại.
- [ ] Không lấy kết quả fixture làm bằng chứng đã chạy runtime hoặc sẵn sàng production.

## Tài liệu tham khảo

Các nguồn SAP sau hỗ trợ xác minh khả năng sản phẩm và hành vi theo tuyến. Hợp đồng R1, tên object logic, fixture, số liệu, SLA, manifest và các cổng trong bài là thiết kế học tập riêng. Khi triển khai phải chọn đúng phiên bản tài liệu và hệ thống; không suy hỗ trợ rộng hơn điều kiện của nguồn.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): ma trận source/target và các load type.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): setting và điều kiện theo chế độ tải; không thay hợp đồng nghiệp vụ của từng nguồn.
3. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html): prerequisite và giới hạn nguồn ABAP.
4. [SAP Help — Connection Types Delivered by SAP](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/94562426f30c475286f50a1e2b45e743.html?locale=en-US&version=LATEST): phân biệt tính năng được hỗ trợ theo connection type.
5. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html): điều khiển và theo dõi run, phân biệt pause/resume với stop.
6. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): bảo vệ theo dòng tại lớp mô hình phù hợp và chiến lược bảo vệ dữ liệu sau thu nhận.
7. [SAP Help — Cloud Storage Provider Sources for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/4d481a2c620f4b52ba65b360299d7719.html?locale=en-US): điều kiện nguồn tệp, gồm tính ổn định nội dung trong initial load.
8. [SAP-docs — SAP Datasphere documentation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): bản tài liệu SAP công khai để đối chiếu nội dung ma trận khi trang Help Portal cần tải nội dung động.
