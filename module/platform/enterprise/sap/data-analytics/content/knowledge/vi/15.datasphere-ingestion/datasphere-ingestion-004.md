# Thực hiện nạp đầu và kiểm tra dữ liệu vào đích

> **Trọng tâm bài học:** Nạp đầu chưa kết thúc về mặt nghiệp vụ khi thanh tiến trình đạt 100%. Người phụ trách sản phẩm dữ liệu cần trả lời được: đã sao chép đúng tập chứng từ nào, tại mốc nguồn nào, có thiếu hoặc lặp khóa không, giá trị và tiền tệ có giữ nguyên không, và dữ liệu đó đã đủ điều kiện cho báo cáo hay vẫn phải giữ lại để xử lý.
> **Nguyên tắc cốt lõi:** Chỉ nghiệm thu khi đường cơ sở nguồn, tập đích và bằng chứng vận hành cùng phạm vi; trạng thái hoàn tất kỹ thuật không thay thế kiểm tra dữ liệu.

## Mục tiêu học tập

- Chốt đường cơ sở nguồn, phạm vi đối chiếu, grain, khóa đầy đủ và quy ước tiền tệ trước khi chạy.
- Phân biệt trạng thái chạy kỹ thuật với kết luận nghiệm thu dữ liệu.
- Thu thập bằng chứng ở cấp flow, object, partition và ở tập dữ liệu đích có thể truy vấn.
- Phát hiện tải một phần, trùng khóa, sai thuộc tính và sai tổng theo từng đồng tiền dù số dòng bằng nhau.
- Kiểm tra riêng hành vi thử lại và quy tắc chống lặp, thay vì coi một lần chạy thành công là bằng chứng cho mọi lần chạy sau.

Bài học thuộc chương **Luồng nạp Datasphere** của module **SAP_DATA_ANALYTICS**. Phạm vi là lần nạp đầu của một replication flow đã được thiết kế, kiểm tra tương thích và triển khai trong môi trường học tập được phép. Không hướng dẫn lại việc tạo connection hay toàn bộ trình thiết kế flow. Đích minh họa là local table trong **standard space**, không phải local table (file), Kafka hay một đích lưu trữ đám mây.

> **Ranh giới thực hành:** Toàn bộ tên object, mốc thời gian, chứng từ và số tiền bên dưới là tổng hợp. Mã JavaScript chỉ xử lý mảng trong bộ nhớ, không kết nối SAP, không gọi API, không ghi bảng hay file. Các thao tác giao diện được mô tả để hiểu runbook, không phải yêu cầu chạy flow thật. Không nhập mật khẩu, token, chuỗi kết nối hoặc dữ liệu cá nhân vào bài tập.

## 1. Xác định chính xác điều cần chứng minh

### 1.1 Nạp đầu là một đường cơ sở, không phải lịch sử thay đổi

SAP mô tả **Initial Only** là sao chép dữ liệu có ở object nguồn lúc bắt đầu lần chạy rồi kết thúc. **Initial and Delta** tạo dữ liệu nền ban đầu rồi tiếp tục chuyển thay đổi theo cơ chế được hỗ trợ. Cả source và target phải hỗ trợ kiểu nạp đã chọn. Trong bài này, dùng **Initial Only** để tách bài toán nghiệm thu nền dữ liệu khỏi bài toán thay đổi sau đó. [SAP: Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md)

Không suy ra từ mô tả đó rằng mọi connector đều tạo một snapshot giao dịch nhất quán xuyên nhiều bảng tại cùng một thời điểm. Mốc thời gian bắt đầu chạy là thông tin vận hành; khả năng dựng lại đúng dữ liệu ở mốc đó phải được xác nhận cho nguồn và cơ chế trích xuất cụ thể.

Ví dụ, truy vấn nguồn lúc 09:10 sau khi flow bắt đầu lúc 09:00 có thể thấy chứng từ mới hoặc bản sửa phát sinh trong khoảng này. Chênh lệch với đích không tự động chứng minh flow mất dữ liệu. Ngược lại, lấy số nguồn mới nhất làm chuẩn rồi bỏ qua các dòng không khớp cũng không chứng minh lần nạp đầu đúng.

### 1.2 Hợp đồng đối chiếu trước khi chạy

Lập một hợp đồng ngắn, được chủ dữ liệu xác nhận. Bảng dưới là **quy ước của tình huống học tập**, không phải metadata mặc định của một CDS chuẩn SAP.

| Nội dung | Giá trị của tình huống |
|---|---|
| Mục đích | Kiểm tra dữ liệu nền chứng từ tháng 10 trước khi dùng cho mô hình báo cáo |
| Nguồn logic | Object tổng hợp `SYN_JOURNAL_ITEM`, hệ thống `S4_TRAIN`, client `100` |
| Đích logic | `TRAIN_FIN` / `SYN_JOURNAL_ITEM_RAW`, local table trong standard space |
| Loại nạp | Initial Only; không chạy delta trong thí nghiệm |
| Mốc tham chiếu | Snapshot tổng hợp `SYN_BASE_202610_01`, tại `2026-11-03T02:00:00Z` |
| Bộ lọc | Company `C100`, ledger `0L`, fiscal year `2026`, period `2026-10` |
| Grain | Một dòng chứng từ ở ledger, company và năm tài chính xác định |
| Khóa đầy đủ | `system, client, ledger, company, fiscalYear, document, item` |
| Thuộc tính cần giữ | `period, currency, signedMinor` cùng toàn bộ khóa |
| Quy ước tiền | `signedMinor` là chuỗi số nguyên có dấu; VND có 0, USD có 2 chữ số thập phân trong fixture |
| Dung sai | Bằng tuyệt đối ở đơn vị nhỏ nhất vì bài này không quy đổi hay làm tròn |
| Điểm chốt | Tập đích đọc lại sau khi nạp đầu hoàn tất; chưa cho downstream coi là dữ liệu đã nghiệm thu |

Không dùng `document` đơn lẻ làm khóa. Một số chứng từ có thể trùng số giữa company, năm, client hoặc ledger. Không đổi `"001"` thành `1`: số 0 đầu là một phần biểu diễn khóa của fixture. Trên dữ liệu SAP thật phải dùng đầy đủ metadata và ý nghĩa của object đã chọn, không áp nguyên tên cột tổng hợp ở đây cho ACDOCA hoặc một CDS bất kỳ.

`currency` không nằm trong khóa của tình huống. Nếu một dòng giữ nguyên khóa nhưng USD bị biến thành VND, đó là **sai thuộc tính**, không phải một chứng từ hợp lệ mới. Tương tự, giữ nguyên khóa mà thay dấu số tiền là lỗi nội dung.

### 1.3 Mốc nguồn có thể đối chiếu lại

Có ba phương án hợp lệ về mặt thiết kế kiểm chứng, tùy khả năng thực tế của nguồn:

1. Nguồn cung cấp một snapshot hoặc phiên bản có thể đọc lại với cùng phạm vi.
2. Chủ nguồn cho phép một cửa sổ dữ liệu ổn định và xác nhận không có thay đổi trong phạm vi đối chiếu.
3. Không thể giữ nguyên nguồn: lưu bằng chứng đầu/cuối và tách thay đổi hợp lệ trong cửa sổ, hoặc ghi kết luận **chưa xác định** cho độ đầy đủ tại mốc mong muốn.

Không tự đóng băng hệ thống, khóa bảng hay thay cấu hình nguồn chỉ để đạt một bài thực hành. `MAX(updated_at)` không thay thế một snapshot: nó không cho biết các dòng cùng timestamp, dòng xóa hoặc một bản sửa chưa thấy. Nếu không có bằng chứng để dựng lại đường cơ sở, không ký nhận tính đầy đủ tuyệt đối.

## 2. Preflight: cổng kiểm tra trước hành động Run

### 2.1 Những điều phải xác nhận

| Cổng kiểm tra | Bằng chứng cần có | Nếu chưa đạt |
|---|---|---|
| Đúng môi trường | Tenant, space, source object, target object đúng phạm vi được giao | Không chạy; không dựa vào tên hiển thị gần giống |
| Đủ quyền tối thiểu | Người vận hành được phép chạy; người kiểm tra được phép đọc đúng phạm vi nguồn/đích | Nhờ người quản trị cấp quyền phù hợp, không dùng tài khoản khác để lách hạn chế |
| Flow đúng phiên bản | Bản triển khai tương ứng cấu hình đã duyệt, khóa và bộ lọc không đổi | Chốt lại phiên bản trước khi lấy số chuẩn |
| Trạng thái đích ban đầu | Đích trống hay có dữ liệu; tác động giữ/xóa/ghi đè đã được hiểu và phê duyệt | Không thử bằng cách xóa dữ liệu |
| Tương thích | Source, target, kiểu nạp và setting theo đúng connection/object | Quay lại bước xác minh tương thích, không đổi tùy chọn để “chạy được” |
| Đường cơ sở nguồn | Mã snapshot, bộ lọc, người xác nhận, thời điểm, số dòng và tổng theo đồng tiền | Giữ trạng thái chờ đối chiếu |
| Khả năng vận hành | Không có lần chạy xung đột; cửa sổ tải và dung lượng phù hợp môi trường | Phối hợp người vận hành, không tăng song song tùy ý |
| Kế hoạch thất bại | Biết ai đọc log, ai quyết định thử lại, và downstream giữ dữ liệu thế nào | Chưa phát lệnh chạy |

SAP yêu cầu các quyền theo space cho việc xem log, chạy và lập lịch; quyền đọc log không đồng nghĩa quyền chạy. Trạng thái ở màn danh sách có thể chưa cập nhật ngay, vì vậy cần mở run details để đọc trạng thái hiện tại. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

**Cổng đúng phiên bản không chỉ là có nhãn “đã deploy”.** Gắn bằng chứng cấu hình được duyệt với bản triển khai thực sự dùng cho lần chạy; ghi rõ khóa, projection/bộ lọc và đích. Run settings có thể được người có quyền thay đổi sau deploy, nên còn phải ghi nhận giá trị đang có hiệu lực, không chỉ bản thiết kế từng được duyệt. Nếu chưa liên kết được hai phía, giữ HOLD; không tự tạo version ID hay chạy thử để đoán cấu hình. Đây là cách tổ chức bằng chứng của runbook, không phải một status bổ sung của SAP. [SAP: Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md)

### 2.2 Hiểu tác động lên dữ liệu đã có

Một lần chạy lại không mặc nhiên là phép cộng an toàn vào đích. Với database table, SAP mô tả **Delete All Before Loading** có thể xóa nội dung trước khi nạp, giữ cấu trúc bảng. Khi không bật, dữ liệu mới được chèn và dữ liệu có khóa đã tồn tại, thay đổi ở nguồn được cập nhật theo chế độ UPSERT. Hành vi và tùy chọn còn phụ thuộc loại đích. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Do đó, trước một lần chạy được phép trong sandbox thật, phải đọc setting thực tế ở cả flow và object liên quan. Không chọn xóa trước để che lỗi trùng. Không giả định UPSERT sẽ sửa mọi lỗi thiết kế khóa: nếu khóa bị khai báo thiếu `item`, hai dòng hợp lệ có thể bị coi là cùng một dòng.

Trong thí nghiệm này không có bảng thật. Các tập `targetFaithful`, `targetBad` và `targetFixed` trong bộ nhớ là ba **ca kiểm tra độc lập**, không phải ba lần ghi nối vào cùng một đích.

## 3. Trình tự vận hành và chuỗi bằng chứng

```mermaid
flowchart TD
    A["Chốt phạm vi và đường cơ sở nguồn"] --> B{"Preflight đạt?"}
    B -- Chưa --> H["HOLD: không phát lệnh chạy"]
    B -- Đạt --> C["Trong sandbox được phép: khởi chạy một lần"]
    C --> D["Theo dõi flow, object, partition và log"]
    D --> E{"Nạp đầu kỹ thuật hoàn tất?"}
    E -- Lỗi hoặc chưa rõ --> I["Giữ bằng chứng và đánh giá phục hồi"]
    E -- Có --> F["Đọc tập đích và chạy kiểm tra dữ liệu"]
    F --> G{"Đủ, duy nhất, đúng nội dung và chất lượng?"}
    G -- Không --> J["HOLD: không nghiệm thu downstream"]
    G -- Có --> K["Ghi biên bản PASS theo đúng mốc và phạm vi"]
```

Một runbook cho người có quyền trong hệ thống học tập được phép có thể theo trình tự sau. Bài này chỉ mô phỏng phần đọc và kiểm chứng:

1. Ghi tên kỹ thuật flow, object, space, mã đường cơ sở và thời điểm bắt đầu dự kiến. Xác nhận lại setting có tác động lên đích.
2. Từ flow đã deploy trong Data Builder hoặc Flows monitor, phát một lệnh Run theo quy trình của môi trường. SAP mô tả Deploy là bước làm flow sẵn sàng chạy, sau đó mới Run. Không coi việc lưu thiết kế là bằng chứng đã nạp. [SAP: Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md)
3. Mở **Monitoring > Data Integration > Flows**, vào đúng run details. Ghi nhận ID lần chạy nếu giao diện cung cấp, thời điểm quan sát và trạng thái; không chỉ lưu ảnh tên flow.
4. Kiểm tra từng object dự kiến. Với object lỗi hoặc đang thử lại, xem partition và thông điệp liên quan. Không lấy một object đã xong để suy ra toàn flow đã đủ dữ liệu.
5. Khi lần nạp đầu hoàn tất về kỹ thuật, đọc tập đích bằng quyền được cấp, với đúng bộ lọc và ngữ nghĩa đã chốt. Nếu dữ liệu còn thay đổi do writer khác, phải có cách cô lập tập đọc hoặc kết luận chưa xác định.
6. Chạy các phép đối chiếu dưới đây, lưu kết quả cùng mốc đọc đích. Chỉ khi cả kiểm tra kỹ thuật và dữ liệu đều đạt mới ghi PASS cho đúng phạm vi.

### 3.1 Bảng quan sát tối thiểu

| Lớp | Ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Flow/run | Tên kỹ thuật, run, thời điểm, trạng thái, thông điệp | Đang xem đúng lần chạy không? |
| Object | Danh sách object mong đợi và trạng thái từng object | Có object nào chưa xong hoặc bị loại khỏi flow không? |
| Partition | Trạng thái, count liên quan, lỗi, Correlation ID nếu có | Có phần nào lỗi dù phần khác đã chuyển xong không? |
| Phạm vi nguồn | Số dòng chuẩn cùng snapshot và bộ lọc | Chuẩn có cùng thời điểm và phạm vi với đích không? |
| Đích đọc lại | Count vật lý, số khóa phân biệt, bản ghi lỗi | Đích thực sự chứa gì, không chỉ runtime đã xử lý gì? |
| Nghiệp vụ | Thiếu/thừa khóa, thuộc tính sai, tổng theo currency | Dữ liệu đã đủ điều kiện cho sản phẩm báo cáo chưa? |

SAP cung cấp metrics theo object và partition, bao gồm số bản ghi nguồn/đích, trạng thái, Correlation ID và thông tin retry. Các count phải được đọc theo đúng cấp và mô tả metric; Operations hoặc số lần chuyển không tự chứng minh số khóa nghiệp vụ duy nhất ở bảng đích. [SAP: Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md)

Các số có thể xuất hiện trễ; có trường hợp tối ưu hóa không hiển thị count và metrics lịch sử không truy xuất được. Thiếu metric là **thiếu bằng chứng**, không phải count bằng 0. Lưu bằng chứng phù hợp khi còn khả dụng; khi chia sẻ log phải kiểm tra quyền xem và che thông tin nhạy cảm. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

### 3.2 Trạng thái nào cho phép kết luận gì?

- **Running/Retrying:** chưa thể nghiệm thu tập đầy đủ. Việc một số dòng đã có ở đích không đồng nghĩa phần còn lại sẽ chắc chắn đến.
- **Completed ở Initial Only:** bằng chứng hoàn tất kỹ thuật của lần chạy, vẫn phải đối chiếu dữ liệu.
- **Active ở Initial and Delta:** có thể là trạng thái bình thường của flow dài hạn, không nên chờ toàn flow kết thúc như Initial Only. Khi đó phải xác minh riêng giai đoạn initial và mốc delta; ca này nằm ngoài thí nghiệm Initial Only hiện tại. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)
- **Không rõ mốc nguồn hoặc không đọc được đích:** ghi UNKNOWN/HOLD trong biên bản nghiệm thu, không đổi thành PASS chỉ vì flow màu xanh.

`PASS`, `HOLD`, `UNKNOWN` trong bài là kết luận kiểm chứng do nhóm học tập quy định, **không phải status API của SAP**. Tương tự, “quarantine” dưới đây là danh sách cách ly logic do phép kiểm tra trong bộ nhớ tạo ra, không phải lời khẳng định replication flow nào cũng có cơ chế cách ly từng dòng.

## 4. Bộ dữ liệu tổng hợp để đối chiếu

### 4.1 Dữ kiện đầu vào

Mỗi dòng trong bảng thừa hưởng `system=S4_TRAIN`, `client=100`, `ledger=0L`, `fiscalYear=2026`. Mã `Rxx` chỉ là nhãn fixture, không tham gia khóa hay mapping.

| Nhãn | Company | Period | Document | Item | Currency | signedMinor |
|---|---|---|---|---|---|---:|
| R01 | C100 | 2026-10 | 0000001001 | 001 | VND | 1200000 |
| R02 | C100 | 2026-10 | 0000001001 | 002 | VND | -200000 |
| R03 | C100 | 2026-10 | 0000001002 | 001 | USD | 12345 |
| R04 | C100 | 2026-10 | 0000001002 | 002 | USD | -345 |
| R05 | C100 | 2026-10 | 0000001003 | 001 | VND | 0 |
| R06 | C100 | 2026-10 | 0000001004 | 001 | VND | 500000 |
| R07 | C100 | 2026-10 | 0000001004 | 002 | VND | -500000 |
| R08 | C100 | 2026-10 | 0000001005 | 001 | USD | 100 |
| R09 | C200 | 2026-10 | 0000001006 | 001 | VND | 999000 |
| R10 | C100 | 2026-11 | 0000001007 | 001 | VND | 88000 |
| R11 | C100 | 2026-10 | 0000001008 | null | VND | 70000 |
| R12 | C100 | 2026-10 | 0000001009 | 001 | null | 20000 |

R09 và R10 nằm ngoài phạm vi. R11 thiếu một phần khóa; R12 thiếu tiền tệ. Hai dòng này thuộc phạm vi bộ lọc nhưng chưa đủ điều kiện sử dụng nghiệp vụ. Không đổi null thành chuỗi `"null"`, không thay tiền tệ thiếu bằng VND theo suy đoán, không loại âm hoặc số 0 chỉ để tổng “đẹp”.

Với `SYN_BASE_202610_01`:

- Toàn fixture: **12 dòng**.
- Thuộc bộ lọc: **10 dòng**.
- Hợp lệ theo kiểm tra của bài: **8 dòng, 8 khóa**.
- Quarantine logic: **2 dòng**; cả hai phải có lý do và hướng xử lý.

| Currency | Dòng hợp lệ | Tổng dương | Tổng âm | Tổng ròng | Số dòng bằng 0 |
|---|---:|---:|---:|---:|---:|
| VND | 5 | 1700000 | -700000 | 1000000 | 1 |
| USD | 3 | 12445 | -345 | 12100 | 0 |

Các tổng là đơn vị `signedMinor`: `12100` USD nghĩa là **121,00 USD** trong quy ước fixture. Không cộng 1.000.000 VND với 121,00 USD thành một “tổng tiền”. Việc chuyển đổi tỷ giá không thuộc phép đối chiếu sao chép này. Cũng không áp quy tắc chia 100 cho mọi cột tiền tệ SAP: cách biểu diễn nguồn/đích thực tế phải được xác nhận riêng.

### 4.2 Hai ca làm rõ giới hạn của count

**Ca A: bản sao raw trung thực.** Đích có đủ 10 dòng được chọn, bao gồm R11 và R12 còn lỗi. `source_count = target_count = 10` và nội dung raw khớp. Kết luận: sao chép raw đúng fixture, nhưng **HOLD về chất lượng**, chưa được quảng bá như bộ dữ liệu nghiệp vụ đã sạch.

**Ca B: bản sao raw bị hỏng.** Đích vẫn có 10 dòng, nhưng:

1. Thiếu R04.
2. R03 xuất hiện hai lần với cùng khóa và nội dung.
3. R06 thành `510000` thay vì `500000`.
4. R08 bị đổi currency từ USD sang VND, giữ `signedMinor=100`.
5. R11 và R12 vẫn còn lỗi như nguồn.

Ở phần hợp lệ, ca B vẫn có 8 dòng vật lý nhưng chỉ **7 khóa phân biệt**. Có **1 khóa thiếu**, **1 bản sao dư của khóa lặp**, **2 khóa sai thuộc tính**. Tổng ròng phần hợp lệ thành **1010100 VND** và **24690 USD**. Nếu chỉ so 10 với 10, hoặc chỉ so 8 với 8 sau khi bỏ dòng lỗi, cả hai cách đều bỏ sót vấn đề.

Không lấy `DISTINCT` toàn bảng để che ca B: nó chỉ có thể bỏ bản sao giống nhau, không tạo lại R04 và không biết giá trị nào của R06/R08 là đúng. Không dùng tổng ròng thay cho kiểm tra dòng: R06 và R07 cộng bằng 0 ở nguồn nhưng vẫn là hai dòng phải có mặt.

## 5. Oracle trong bộ nhớ: tự chạy và tự đối chiếu

Oracle là bộ tính kết quả kỳ vọng cho **fixture**. Nó không tái hiện thuật toán phân trang, commit, retry, UPSERT hay phân quyền của SAP. Chạy bằng JavaScript có hỗ trợ BigInt, chẳng hạn Node.js; không cần thư viện ngoài. Chỉ dùng dữ liệu khai báo trong khối mã, không thay bằng dữ liệu thật hoặc thông tin đăng nhập.

Thứ tự kiểm tra được cố ý tách ra:

1. Lọc **nguồn chuẩn** theo hợp đồng, không âm thầm lọc bỏ dòng ngoài phạm vi ở đích.
2. Lập danh sách lỗi dữ liệu, giữ được nhãn và lý do.
3. Đối chiếu tập raw dưới dạng đa tập: giữ cả số lần xuất hiện.
4. Với dòng hợp lệ: kiểm tra khóa nguồn, khóa đích, thiếu/thừa và thuộc tính.
5. Tính tổng theo currency, dùng số nguyên chính xác.
6. Chỉ PASS khi mọi điều kiện đều đạt. Một kết quả raw khớp nhưng nguồn còn lỗi vẫn HOLD.

```javascript
"use strict";

const keyFields = [
  "system", "client", "ledger", "company", "fiscalYear", "document", "item"
];
const payloadFields = [...keyFields, "period", "currency", "signedMinor"];
const row = (id, document, item, currency, signedMinor,
             company = "C100", period = "2026-10") => ({
  id, system: "S4_TRAIN", client: "100", ledger: "0L",
  company, fiscalYear: "2026", document, item, period, currency, signedMinor
});
const source0 = [
  row("R01", "0000001001", "001", "VND", "1200000"),
  row("R02", "0000001001", "002", "VND", "-200000"),
  row("R03", "0000001002", "001", "USD", "12345"),
  row("R04", "0000001002", "002", "USD", "-345"),
  row("R05", "0000001003", "001", "VND", "0"),
  row("R06", "0000001004", "001", "VND", "500000"),
  row("R07", "0000001004", "002", "VND", "-500000"),
  row("R08", "0000001005", "001", "USD", "100"),
  row("R09", "0000001006", "001", "VND", "999000", "C200"),
  row("R10", "0000001007", "001", "VND", "88000", "C100", "2026-11"),
  row("R11", "0000001008", null, "VND", "70000"),
  row("R12", "0000001009", "001", null, "20000")
];
const inScope = r => r.system === "S4_TRAIN" && r.client === "100"
  && r.ledger === "0L" && r.company === "C100"
  && r.fiscalYear === "2026" && r.period === "2026-10";
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const payload = r => JSON.stringify(payloadFields.map(f => r[f]));
const errors = r => {
  const e = [];
  if (keyFields.some(f => typeof r[f] !== "string" || r[f].length === 0)) {
    e.push("MISSING_OR_INVALID_KEY");
  }
  if (!["VND", "USD"].includes(r.currency)) e.push("INVALID_CURRENCY");
  if (typeof r.signedMinor !== "string" || !/^-?\d+$/.test(r.signedMinor)) {
    e.push("INVALID_AMOUNT");
  }
  return e;
};
const splitQuality = rows => ({
  valid: rows.filter(r => errors(r).length === 0),
  rejected: rows.filter(r => errors(r).length > 0)
    .map(r => ({id: r.id, reasons: errors(r)}))
});
const group = rows => {
  const m = new Map();
  for (const r of rows) {
    const k = key(r);
    if (!m.has(k)) m.set(k, []);
    m.get(k).push(r);
  }
  return m;
};
const duplicateCopies = groups => [...groups.values()]
  .reduce((n, rs) => n + Math.max(0, rs.length - 1), 0);
const totals = rows => {
  const m = new Map();
  for (const r of rows) {
    m.set(r.currency, (m.get(r.currency) || 0n) + BigInt(r.signedMinor));
  }
  return Object.fromEntries([...m].sort(([a], [b]) => a.localeCompare(b))
    .map(([c, amount]) => [c, amount.toString()]));
};
const rawSignature = rows => JSON.stringify(rows.map(payload).sort());
const check = (source, target) => {
  const selected = source.filter(inScope);
  const s = splitQuality(selected);
  const t = splitQuality(target.filter(inScope));
  const sg = group(s.valid), tg = group(t.valid);
  const missing = [...sg.keys()].filter(k => !tg.has(k));
  const extra = [...tg.keys()].filter(k => !sg.has(k));
  const mismatch = [...sg.keys()].filter(k => sg.get(k).length === 1
    && tg.has(k) && tg.get(k).length === 1
    && payload(sg.get(k)[0]) !== payload(tg.get(k)[0]));
  const result = {
    sourceRows: selected.length, targetRows: target.length,
    outsideTargetScope: target.filter(r => !inScope(r)).length,
    rawCopyEqual: rawSignature(selected) === rawSignature(target),
    sourceRejected: s.rejected, targetRejected: t.rejected,
    targetValidRows: t.valid.length, targetDistinctKeys: tg.size,
    sourceDuplicateCopies: duplicateCopies(sg),
    targetDuplicateCopies: duplicateCopies(tg),
    missingKeys: missing.length, extraKeys: extra.length,
    mismatchedKeys: mismatch.length,
    sourceTotals: totals(s.valid), targetTotals: totals(t.valid)
  };
  result.pass = result.rawCopyEqual && result.outsideTargetScope === 0
    && s.rejected.length === 0 && t.rejected.length === 0
    && result.sourceDuplicateCopies === 0 && result.targetDuplicateCopies === 0
    && missing.length === 0 && extra.length === 0 && mismatch.length === 0;
  return result;
};
const assert = (condition, message) => {
  if (!condition) throw new Error(message);
};
const targetFaithful = source0.filter(inScope).map(r => ({...r}));
const targetBad = targetFaithful.filter(r => r.id !== "R04").map(r => {
  if (r.id === "R06") return {...r, signedMinor: "510000"};
  if (r.id === "R08") return {...r, currency: "VND"};
  return {...r};
});
targetBad.push({...source0.find(r => r.id === "R03")});
const a = check(source0, targetFaithful);
const b = check(source0, targetBad);
assert(a.rawCopyEqual && !a.pass && a.sourceRejected.length === 2, "case A");
assert(b.targetRows === 10 && b.targetDistinctKeys === 7, "case B counts");
assert(b.missingKeys === 1 && b.targetDuplicateCopies === 1
  && b.mismatchedKeys === 2 && !b.pass, "case B detail");
assert(b.targetTotals.VND === "1010100" && b.targetTotals.USD === "24690",
  "case B totals");

// Ca độc lập: chủ nguồn đã xác nhận hai sửa lỗi, tạo snapshot mới.
// Đây là dữ kiện tổng hợp, không sửa SAP và không thay source0.
const source1 = source0.map(r => r.id === "R11" ? {...r, item: "001"}
  : r.id === "R12" ? {...r, currency: "VND"} : {...r});
const targetFixed = source1.filter(inScope).map(r => ({...r}));
const c = check(source1, targetFixed);
assert(c.pass && c.targetRows === 10 && c.targetDistinctKeys === 10, "case C");
assert(c.targetTotals.VND === "1090000" && c.targetTotals.USD === "12100",
  "case C totals");

// Kiểm tra retry/replay riêng: giả lập gửi lại R01 giống hệt.
const replay = [...targetFixed.map(r => ({...r})), {...targetFixed[0]}];
const d = check(source1, replay);
assert(!d.pass && d.targetRows === 11 && d.targetDuplicateCopies === 1,
  "replay must be detected");

// Quy tắc học tập: chỉ gộp các bản sao có cùng khóa VÀ cùng payload.
// Gặp nội dung xung đột thì không chọn bản đầu/cuối; không trả bộ dữ liệu dùng được.
const dedupExact = rows => {
  const m = new Map(), conflicts = [];
  for (const r of rows) {
    if (errors(r).length > 0) throw new Error("invalid dedup input");
    const k = key(r);
    if (!m.has(k)) m.set(k, {...r});
    else if (payload(m.get(k)) !== payload(r)) conflicts.push(k);
  }
  return {rows: conflicts.length === 0 ? [...m.values()] : null, conflicts};
};
const cleanReplay = dedupExact(replay);
const e = check(source1, cleanReplay.rows);
assert(e.pass && cleanReplay.conflicts.length === 0, "exact replay dedup");
const conflictingReplay = [...targetFixed,
  {...targetFixed[0], signedMinor: "1200001"}];
const conflict = dedupExact(conflictingReplay);
assert(conflict.rows === null && conflict.conflicts.length === 1,
  "conflicting replay must be held");

for (const [name, value] of Object.entries({
  A_raw_faithful: a, B_raw_corrupted: b, C_new_baseline: c,
  D_replayed: d, E_exact_dedup: e
})) console.log(name, JSON.stringify(value));
console.log("CONFLICTS", conflict.conflicts.length, "ROWS", conflict.rows);
console.log("ALL_SYNTHETIC_ASSERTIONS_PASSED");
```

### 5.1 Kết quả kỳ vọng và cách đọc

| Ca | Dòng đích raw | Khóa hợp lệ phân biệt | Quarantine nguồn/đích | Thiếu / lặp dư / sai thuộc tính | Kết luận |
|---|---:|---:|---|---|---|
| A: sao chép trung thực | 10 | 8 | 2 / 2 | 0 / 0 / 0 | HOLD chất lượng, dù `rawCopyEqual=true` |
| B: đích bị hỏng | 10 | 7 | 2 / 2 | 1 / 1 / 2 | HOLD cả tính toàn vẹn lẫn chất lượng |
| C: đường cơ sở mới đã sửa | 10 | 10 | 0 / 0 | 0 / 0 / 0 | PASS cho snapshot mới |
| D: gửi lại R01 giống hệt | 11 | 10 | 0 / 0 | 0 / 1 / 0 | HOLD trước khi xử lý bản sao |
| E: gộp bản sao giống hệt trong bộ nhớ | 10 | 10 | 0 / 0 | 0 / 0 / 0 | PASS đối với quy tắc fixture |

Cuối chương trình phải có `CONFLICTS 1 ROWS null` và `ALL_SYNTHETIC_ASSERTIONS_PASSED`. Cột “lặp dư” đếm bản sao vượt quá một dòng cho mỗi khóa, không đếm số nhóm khóa lặp. Các phép kiểm tra thiếu/sai thuộc tính chỉ xét phần hợp lệ; do đó chúng không thay thế số dòng quarantine.

Ở ca C, R11 được chủ nguồn tổng hợp xác nhận `item=001`, R12 được xác nhận `currency=VND`, tạo snapshot **`SYN_BASE_202610_02`**. Không sửa kết quả cũ để làm ca A thành PASS. Đường cơ sở mới có 10 dòng hợp lệ, tổng VND **1090000**, USD **12100**. Cần lưu quan hệ giữa lần sửa, đường cơ sở mới và lần nghiệm thu mới.

`sourceTotals` và `targetTotals` của chương trình dùng phần hợp lệ, nên không đại diện tổng tiền của các dòng thiếu currency. Không có tổng tiền “hợp lệ theo tiền tệ” cho R12 ở snapshot đầu; bỏ nó khỏi phép cộng có giải thích khác hẳn xóa nó khỏi bằng chứng.

### 5.2 Những gì oracle chưa chứng minh

Chương trình không kiểm tra metadata thật, kiểu DECIMAL, lỗi encoding do connector, row-level authorization, khả năng đọc nhất quán của nguồn, tốc độ chuyển, giới hạn dung lượng hoặc độ bền commit. Nó cũng không chứng minh SAP sẽ tự gộp đúng `replay` như hàm `dedupExact`.

Muốn kiểm tra runtime thật cần một kế hoạch thử nghiệm riêng trong sandbox được cấp phép, đối chiếu trạng thái trước/sau bằng dữ liệu tổng hợp và theo chính tài liệu của connection. Không lấy thông báo assertion thành công để báo “đã nạp thành công vào SAP Datasphere”. Kết quả chính xác ở đây là **oracle fixture đã chạy đúng các ca đã khai báo**.

## 6. Lỗi một phần, quarantine và quyết định thử lại

### 6.1 Phân loại trước khi chọn hành động

| Quan sát | Chẩn đoán có thể đặt ra | Cần kiểm tra tiếp | Không được làm vội |
|---|---|---|---|
| Một partition lỗi, phần khác có dữ liệu | Tải một phần hoặc đang phục hồi | Object/partition, thời điểm tiến triển, message và retry reason | Nghiệm thu vì count “gần đủ” |
| Count nguồn/đích bằng nhau, khóa thiếu/lặp | Hai lỗi bù nhau về số lượng | Anti-join hai chiều và nhóm khóa lặp | Chỉ chạy lại tổng count |
| Khóa đủ nhưng amount/currency sai | Lỗi mapping, biểu diễn hoặc đường cơ sở khác | So từng cột, đơn vị tiền, phiên bản dữ liệu | Sửa số tiền trực tiếp ở đích để khớp tổng |
| Đích ít hơn nguồn, người kiểm tra bị giới hạn quyền | Có thể đang so hai tập được phân quyền khác nhau | Phạm vi quyền và bộ lọc của hai phép đọc | Bỏ hoặc lách kiểm soát truy cập |
| Raw khớp nhưng có khóa/currency thiếu | Sao chép đúng dữ liệu nguồn chưa đạt chất lượng | Chủ dữ liệu và cách giải quyết từng dòng | Tự tạo khóa hay mặc định tiền tệ |
| Metrics tăng nhưng tập truy vấn chưa khớp | Có thể đang chạy, dữ liệu chưa ổn định hoặc đang đọc sai lớp | Trạng thái initial, object, đích thực và mốc đọc | Đồng nhất counter chuyển với số dòng sẵn sàng |

Danh sách quarantine logic tối thiểu nên chứa mã đường cơ sở, nhãn hoặc khóa có thể xác định, lý do, chủ xử lý và trạng thái xử lý. Không nên đưa toàn bộ chứng từ thật vào log kiểm tra nếu chỉ cần khóa và mã lỗi. Trong bài, nhãn R11/R12 đủ để xác định dòng fixture.

Dữ liệu quarantine có thể vẫn tồn tại ở lớp raw để giữ bằng chứng, nhưng không được tự động đi vào mô hình báo cáo đã được công bố là sạch. Nếu thiết kế thực tế cho phép một sản phẩm dữ liệu thiếu một phần, chủ dữ liệu phải phê duyệt rõ phạm vi, tác động, cảnh báo và thời hạn; điều đó không biến nó thành bản sao đầy đủ.

### 6.2 Retry, resume và restart không phải một hành động

SAP mô tả flow có thể tự tiếp tục tại điểm lỗi với lỗi tạm thời; lỗi lâu dài đòi hỏi xử lý và tiếp tục thủ công. Không vì thấy `Retrying` mà lập tức phát thêm một lần Run. [SAP: Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md)

Tài liệu cũng phân biệt **pause/resume** với **restart object**: restart object bắt đầu lại từ đầu; hành động này có hạn chế theo run setting. Với Initial Only, Stop xóa runtime state và lần chạy tiếp theo bắt đầu từ đầu. Vì vậy, trước khi phục hồi phải đọc đúng loại flow và setting, không áp lời khuyên “restart là xong” cho mọi trường hợp. [SAP: Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md)

Quy trình quyết định an toàn:

1. Giữ nguyên bằng chứng lỗi: flow/run/object/partition, thông điệp, mốc nguồn, mốc đọc đích và kết quả kiểm tra. Không xóa log để chạy lại cho “sạch”.
2. Xác định lỗi tạm thời, cấu hình, quyền, dữ liệu hay chưa đủ thông tin. Kiểm tra việc retry có đang tiến triển và có phù hợp cửa sổ vận hành không.
3. Chốt hành động và tác động trước/sau: tiếp tục runtime cũ hay bắt đầu đường cơ sở mới; đích hiện tại được giữ hay chịu ảnh hưởng gì. Mọi thay đổi thật phải do người có quyền và được phê duyệt thực hiện.
4. Sau phục hồi, chạy lại **toàn bộ** kiểm tra cần thiết. Không chỉ kiểm tra dòng từng lỗi; một thao tác phục hồi sai có thể làm thừa hoặc thiếu dòng khác.
5. Giữ kết luận HOLD cho downstream cho đến khi có bằng chứng đạt. Không dùng dữ liệu một phần như thể đã hoàn tất nạp đầu.

### 6.3 Vì sao phải thử replay và xung đột riêng?

Ca D chứng minh bộ kiểm tra phát hiện bản sao gửi lại giống hệt. Ca E chứng minh **một quy tắc gộp bản sao thuần bộ nhớ** có thể đưa fixture đó về đúng đường cơ sở. Hai điều này chưa chứng minh đúng với bản ghi cùng khóa nhưng nội dung khác.

Thử nghiệm `conflictingReplay` bổ sung cùng khóa R01 với amount `1200001`. Hàm trả `rows=null`, buộc người học dừng lại. Không có timestamp nghiệp vụ, thứ tự thay đổi đáng tin cậy hay quy tắc phiên bản để biết bản nào đúng. “Giữ bản cuối” theo thứ tự mảng không phải một quy tắc nghiệp vụ hợp lệ cho nạp đầu.

Trong hệ thống thật, các tình huống cần thiết kế thử riêng gồm: gửi lại đúng nội dung, gửi lại cùng khóa khác nội dung, tiếp tục sau lỗi giữa chừng và bắt đầu lại sau khi đã có dữ liệu đích. Không gom chúng thành một test “retry thành công”. Không khẳng định exactly-once hoặc idempotent chỉ từ thiết kế khóa hay trạng thái Completed.

## 7. Sản phẩm mẫu: nghiệm thu một bộ dữ liệu nền

### 7.1 Kịch bản đầu-cuối và đầu ra

Nhóm báo cáo tài chính cần nhận chứng từ C100, ledger 0L, kỳ 2026-10 theo hợp đồng ở mục 1.2. Đầu vào là 12 dòng tổng hợp ở mục 4; bộ lọc chọn 10 dòng của snapshot `SYN_BASE_202610_01`. Người kiểm tra chỉ phân tích các mảng trong bộ nhớ, không phát lệnh lên SAP. Sản phẩm giao nhận gồm bảng kiểm soát A–E, danh sách quarantine R11/R12, biên bản HOLD dưới đây và điều kiện nghiệm thu lại.

Chuỗi quyết định hoàn chỉnh là: chốt hợp đồng → đối chiếu ca A hoặc B → giữ HOLD và chỉ rõ lỗi → chủ nguồn xác nhận cách sửa R11/R12 → tạo snapshot mới `SYN_BASE_202610_02` → đối chiếu ca C với đích được tái lập đúng đường cơ sở → ghi PASS cho **ca C trong bộ nhớ**. A và B là hai nhánh đích độc lập ở cùng snapshot đầu, không cộng kết quả hai ca. C cũng là ca độc lập ở snapshot mới, không phải lệnh sửa đích thật hay thay đổi lịch sử kết luận B.

### 7.2 Các quyết định thiết kế và nhánh ngoại lệ

| Quyết định | Vì sao chọn | Bằng chứng trong sản phẩm |
|---|---|---|
| Đối chiếu theo snapshot và phiên bản cấu hình có thể truy vết | Tránh quy sai thay đổi sau mốc nguồn thành mất dòng, hoặc kiểm nhầm một cấu hình draft | Hai baseline có mã riêng; bộ lọc/khóa nằm trong biên bản; runtime thật còn phải nối đúng bản triển khai |
| Giữ raw dưới dạng đa tập trước khi kiểm chất lượng | Một dòng thiếu và một dòng lặp bù nhau về count; loại lỗi sớm có thể làm mất dấu vết | B có 10 dòng nhưng 1 khóa thiếu, 1 bản sao dư và 2 khóa sai thuộc tính |
| Tách quarantine và tổng theo currency, dùng số nguyên minor units | Không đoán khóa/tiền tệ và không trộn các đơn vị tiền; số âm và số 0 vẫn có ý nghĩa | R11/R12 có lý do; tổng hợp lệ VND/USD tách biệt; R05 vẫn được kiểm hiện diện |
| Thử replay giống hệt và xung đột như hai ca khác nhau | Có thể gộp bản sao giống hệt theo quy tắc fixture nhưng không có cơ sở chọn payload đúng khi xung đột | D giữ HOLD, E PASS sau gộp trong bộ nhớ; xung đột trả `rows=null` |

**Nhánh ngoại lệ:** Nếu R11/R12 chưa được chủ nguồn xác nhận, dừng ở HOLD chất lượng dù raw khớp như A; không tạo ca C bằng cách tự điền giá trị. Nếu nguồn không dựng lại được baseline hoặc thiếu bằng chứng phiên bản triển khai, ghi UNKNOWN/HOLD cho phần chưa chứng minh. Nếu phục hồi tạo hai payload cho cùng khóa, giữ cả bằng chứng xung đột để điều tra, không lấy bản cuối theo thứ tự đọc.

### 7.3 Biên bản nghiệm thu có thể kiểm tra lại

Một biên bản ngắn nên đủ để người khác tái lập kết luận mà không cần tin vào người bấm Run. Ví dụ dưới đây chỉ mô tả **ca B tổng hợp**:

```text
Evidence scope: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Baseline: SYN_BASE_202610_01
Reference instant: 2026-11-03T02:00:00Z
Selection: S4_TRAIN; client=100; ledger=0L; company=C100;
           fiscalYear=2026; period=2026-10
Key: system+client+ledger+company+fiscalYear+document+item
Target sample: targetBad (fixture, không phải bảng SAP đã nạp)
Source selected rows: 10
Target raw rows: 10
Source/target quality rejects: 2/2
Target valid rows / distinct valid keys: 8/7
Missing valid keys / duplicate copies / mismatched valid keys: 1/1/2
Expected valid net: VND=1000000; USD=12100 (minor units)
Observed valid net: VND=1010100; USD=24690 (minor units)
Decision: HOLD
Next: xác minh R04, bản sao R03, mapping R06/R08;
      chủ nguồn giải quyết R11/R12; không chấp nhận downstream.
```

Trong runbook thật, bổ sung version flow triển khai, run/object/partition ID phù hợp, người xác nhận nguồn, mốc kiểm tra đích, vị trí bằng chứng được phép chia sẻ và người ra quyết định. Nếu không quan sát một mục, ghi **chưa quan sát**, không tự điền Completed hoặc một ID giả.

Một điều kiện chấp nhận cho bản sao nền không biến đổi có thể diễn đạt:

> Với đường cơ sở và bộ lọc đã thống nhất, tập đích có đúng đa tập dòng mong đợi; mọi khóa đầy đủ, duy nhất theo grain; không có dòng ngoài phạm vi hoặc lỗi bắt buộc; thuộc tính, dấu tiền và currency giữ nguyên; các tổng kiểm soát khớp; trạng thái nạp đầu và tập đọc đích được liên kết bằng bằng chứng phù hợp.

Ở quy mô lớn, không nhất thiết kéo toàn bảng về máy để so sánh. Có thể thiết kế kiểm tra read-only ở nơi dữ liệu được quản lý: count theo phân vùng nghiệp vụ, nhóm khóa lặp, anti-join, so thuộc tính và tổng theo currency. Nhưng lấy mẫu đơn thuần không đủ chứng minh không thiếu dòng; hash cũng không thay thế kiểm tra phạm vi và ngữ nghĩa. Trong bài này, fixture nhỏ cho phép đối chiếu từng dòng để thấy rõ lỗi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy Completed hoặc count 10/10 là công bố dữ liệu sạch | Nhầm cổng kỹ thuật với cổng toàn vẹn và chất lượng; bỏ lọt B và R11/R12 | Giữ ba kết luận riêng: kỹ thuật, bản sao raw, chất lượng; chỉ PASS khi tất cả bằng chứng bắt buộc đạt |
| Dùng `document,item` hoặc bỏ số 0 đầu | Thu gọn sai grain, có thể gộp chứng từ khác company/client/năm; mất dòng qua khóa sai | Giữ đủ bảy trường khóa và biểu diễn chuỗi; đối chiếu key metadata được duyệt trước Run |
| So đích snapshot đầu với nguồn mới nhất | Chênh lệch thời điểm bị quy thành lỗi nạp, hoặc điều chỉnh chuẩn tùy tiện | Chọn cùng baseline đọc lại được; ghi riêng phát sinh sau mốc; không chứng minh được thì UNKNOWN/HOLD |
| Lấy DISTINCT hoặc giữ bản cuối để chữa lặp | Che số lượng gửi lại; không khôi phục dòng thiếu và có thể giữ payload sai | Báo số bản sao dư; chỉ gộp đúng payload trong ca fixture được quy định; có xung đột thì dừng |
| Cộng VND với USD hoặc bỏ dòng 0/âm | Sai đơn vị kiểm soát, mất dòng hoặc dấu nhưng tổng có thể vẫn có vẻ hợp lý | Tổng riêng currency bằng minor units; kiểm từng khóa/thuộc tính, bao gồm R05 bằng 0 |
| Xóa R11/R12 khỏi bằng chứng hoặc tự điền tiền tệ | Làm mất trách nhiệm xử lý chất lượng và biến dữ liệu đoán thành dữ liệu nguồn | Lưu lý do quarantine, chủ xử lý, baseline; chỉ đối chiếu sửa lỗi theo xác nhận ở baseline mới |
| Bấm Run lại ngay khi Retrying, hoặc kiểm bản draft thay runtime | Có thể khởi động lại sai trạng thái/tác động đích, tạo bằng chứng không thuộc cấu hình được duyệt | Xem run/object/partition hiện tại và run settings có hiệu lực; chốt hành động phục hồi được phép trước, rồi đối chiếu toàn bộ sau phục hồi |

## Bài thực hành

Các bài độc lập, tăng dần từ chốt phạm vi đến thiết kế nghiệm thu. Chỉ tính trên giấy hoặc dùng JavaScript trong bộ nhớ; không chạy SAP, không sửa flow/bảng thật, không dùng bí mật hay dữ liệu cá nhân.

### Bài 1. Lập đường cơ sở và danh sách quarantine

**Đầu vào:** 12 dòng ở mục 4.1, bộ lọc C100/0L/năm 2026/kỳ 2026-10, baseline `SYN_BASE_202610_01`. Giữ nguyên khóa và định nghĩa lỗi trong oracle.

**Yêu cầu đầu ra:** Một bảng gồm số dòng toàn bộ, trong phạm vi, hợp lệ, quarantine; chỉ rõ nhãn ngoài phạm vi và từng lý do quarantine. Tính tổng hợp lệ theo currency và viết một câu quyết định cho ca raw sao chép trung thực. Không tự tạo giá trị cho R11/R12.

### Bài 2. Điều tra bản sao đủ count nhưng sai dữ liệu

**Đầu vào:** Từ targetFaithful, bỏ R04, thêm một bản sao R03, đổi R06 thành 510000 và đổi R08 sang VND; R11/R12 giữ nguyên. Đây chính là ca B, không gộp với kết quả ca C.

**Yêu cầu đầu ra:** Báo cáo raw count, valid count, distinct valid keys, số khóa thiếu, bản sao dư, khóa sai thuộc tính, tổng VND và USD. Liệt kê các nhãn cần kiểm tra và giải thích vì sao count bằng nhau không đủ nghiệm thu.

### Bài 3. Kiểm chứng hai trường hợp biên độc lập

**Đầu vào:** Dùng targetFixed và source1 của baseline mới. Ca Z chỉ bỏ R05; ca X chỉ thêm bản sao R01 có signedMinor=1200001. Không cộng dồn Z và X.

**Yêu cầu đầu ra:** Với Z, dự đoán số dòng đích, thiếu khóa, tổng VND/USD và quyết định. Với X, dự đoán số dòng đích, bản sao dư, tổng VND, kết quả `dedupExact` và quyết định. Nêu cổng còn phát hiện lỗi khi tổng tiền vẫn khớp.

### Bài 4. Thiết kế cổng phiên bản và biên bản nghiệm thu lại

**Đầu vào:** Chủ nguồn đã xác nhận R11 item=001 và R12 currency=VND cho `SYN_BASE_202610_02`. Bằng chứng thiết kế được duyệt ghi Initial Only, bộ lọc tháng 10 và đủ bảy trường khóa; màn thiết kế draft hiện mở lại chọn tháng 11. Chưa có bằng chứng draft hay bản được duyệt đang tương ứng với runtime; cũng chưa đọc được run settings có hiệu lực. Đây là dữ kiện giả định, không phải quan sát tenant thật.

**Yêu cầu đầu ra:** Lập hai cổng: (a) quyết định trước khi có bằng chứng runtime và danh sách cần bổ sung, không yêu cầu quyền vượt phạm vi; (b) sau khi xác minh đúng cấu hình và phép đọc tổng hợp targetFixed khớp source1, viết biên bản có baseline, phạm vi, raw/khóa/quarantine, tổng tiền, kết luận fixture và giới hạn chưa kiểm runtime. Kèm một nhánh hành động khi partition chưa xong; không viết rằng đã chạy/deploy SAP.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Toàn bộ 12; trong phạm vi 10; hợp lệ 8; quarantine 2. R09 ngoài company, R10 ngoài period. R11: MISSING_OR_INVALID_KEY vì item=null; R12: INVALID_CURRENCY vì currency=null. Tổng hợp lệ VND=1000000 và USD=12100 minor units. Ca A raw khớp nhưng HOLD chất lượng, vì hai dòng lỗi thuộc phạm vi chưa được giải quyết.

**Bài 2.** Raw 10; hợp lệ 8; khóa hợp lệ phân biệt 7; thiếu 1 (R04), bản sao dư 1 (R03), sai thuộc tính 2 (R06, R08); quarantine nguồn/đích 2/2. VND=1010100; USD=24690. Cần xử lý R04, bản sao R03, mapping R06/R08 cùng R11/R12. Dòng thiếu và dòng lặp bù nhau về count; đổi currency còn đẩy giá trị giữa hai tổng kiểm soát nên phải so từng payload.

**Bài 3.** Z: đích 9 dòng, 9 khóa, thiếu 1, VND=1090000 và USD=12100 không đổi; HOLD vì raw khác và mất khóa R05 dù tổng khớp. X: đích 11 dòng, 10 khóa, bản sao dư 1, VND=2290001, USD=12100; `dedupExact` trả `rows=null`, một xung đột. HOLD vì cùng khóa có hai payload; không có cơ sở chọn 1200000 hay 1200001 theo thứ tự mảng.

**Bài 4.** Cổng (a) HOLD trước Run: cần bằng chứng bản cấu hình được duyệt gắn với bản triển khai đúng flow/object/đích, khóa và bộ lọc tháng 10; cần run settings có hiệu lực và trạng thái đích. Không giả định draft tháng 11 đã hoặc chưa deploy; nhờ người có quyền xác minh, không tự chạy thử. Cổng (b) biên bản fixture ghi SYN_BASE_202610_02, S4_TRAIN/client100/ledger0L/C100/năm2026/kỳ2026-10, khóa bảy trường, raw 10, khóa 10, quarantine 0/0, ngoài phạm vi/thiếu/thừa/lặp/sai đều 0; VND=1090000, USD=12100 minor units; PASS cho ca C trong bộ nhớ, SAP runtime chưa kiểm chứng. Nếu partition chưa xong, giữ HOLD vận hành, lưu run/object/partition và lỗi để người có quyền quyết định phục hồi; không biến kết quả fixture thành PASS tenant thật.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi đọc phần gợi ý.

1. Ca A có 10/10 dòng và raw khớp. Có thể gửi thông báo “dữ liệu đã sạch và sẵn sàng cho báo cáo” không? Phân biệt hai kết luận sao chép và chất lượng.
2. Với ca B, hãy tính lại tổng VND và USD mà không chạy mã. Vì sao thiếu R04 làm tổng USD tăng chứ không giảm?
3. Một người đề xuất khóa `document, item` và chỉ so tổng ròng theo company. Hãy chỉ ra hai rủi ro độc lập từ hợp đồng đối chiếu.
4. Sau khi nạp đầu bắt đầu, nguồn xuất hiện R13 hợp lệ thuộc tháng 10; người kiểm tra đọc nguồn mới nhất nhưng vẫn so đích với snapshot đầu. Cần bằng chứng nào trước khi kết luận mất dòng? Có nên thêm R13 vào chuẩn cũ không?
5. Trong bốn ca độc lập, lần lượt thêm R09 vào đích, xóa R05, đổi dấu R07, hoặc gửi lại R01 với amount khác: cổng nào phải giữ HOLD? Vì sao ca xóa R05 không thể được phát hiện chỉ bằng tổng tiền?
6. Vì sao thành công của `dedupExact(replay)` không cho phép khẳng định replication flow thực có exactly-once? Nếu chỉ đổi tên nhãn fixture R01 thì có nên được coi là thay đổi payload không?
7. Biên bản cho ca C phải khác ca A/B ở baseline và kết luận nào? Có được tái sử dụng mã `SYN_BASE_202610_01` mà không giải thích hai sửa lỗi không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>


**Câu 1.** Không. Ca A khớp đa tập raw nhưng R11 thiếu item và R12 thiếu currency. Có thể ghi “bản sao raw trung thực theo fixture”; phải giữ HOLD ở cổng chất lượng. Không được coi hai dòng lỗi là đã biến mất chỉ vì chúng không vào tổng tiền hợp lệ.

**Câu 2.** VND: `1200000 - 200000 + 0 + 510000 - 500000 + 100 = 1010100`. USD: `12345 + 12345 = 24690`. R04 vốn là `-345`, bỏ nó làm mất một khoản âm, khiến tổng tăng 345; R03 lặp làm tăng thêm 12345; chuyển R08 ra khỏi USD làm giảm 100. Từ tổng chuẩn 12100: `12100 + 345 + 12345 - 100 = 24690`.

**Câu 3.** Khóa thiếu system/client/ledger/company/fiscal year có thể gộp hai dòng hợp lệ khác phạm vi nhận dạng. Tổng ròng theo company trộn VND và USD và còn có thể bỏ sót hai lỗi bù nhau. Ngay cả tổng đúng theo currency cũng chưa chứng minh đủ từng khóa hoặc đúng từng thuộc tính.

**Câu 4.** Cần biết R13 có thuộc đường cơ sở được nạp hay là phát sinh sau mốc nguồn, và khả năng nguồn dựng lại snapshot. Không thêm vào chuẩn cũ một cách âm thầm. Ghi nhận chênh lệch thời điểm; nếu không dựng lại được, kết luận độ đầy đủ tại mốc đang hỏi là chưa xác định hoặc tạo một đường cơ sở mới được phê duyệt.

**Câu 5.** R09 làm `outsideTargetScope>0` và raw không khớp. Xóa R05 làm thiếu khóa dù tổng tiền không đổi. Đổi dấu R07 làm sai thuộc tính và tăng tổng VND thêm 1000000 so với dấu ban đầu. Gửi lại R01 khác amount tạo xung đột cùng khóa; không được chọn bản cuối và `dedupExact` không trả bộ dữ liệu dùng được. Khi thử từng lỗi, giữ các ca độc lập để biết cổng nào phát hiện điều gì.

**Câu 6.** Hàm chỉ kiểm tra quy tắc tổng hợp trong bộ nhớ, không thực hiện network, commit hoặc cơ chế recovery của SAP. Nhãn `id` không tham gia payload nên đổi nhãn không phải thay đổi nghiệp vụ trong fixture. Nếu một trường thật có ý nghĩa đối chiếu thì phải đưa trường đó vào hợp đồng và payload, không tùy ý bỏ như nhãn học tập.

**Câu 7.** Dùng snapshot mới `SYN_BASE_202610_02`, ghi hai sửa lỗi đã được chủ nguồn xác nhận, count 10, 10 khóa, quarantine 0/0, thiếu/thừa/lặp/sai bằng 0; VND 1090000, USD 12100 ở minor units. Ca C đạt trong bộ nhớ, không phải thông báo SAP runtime đã hoàn tất. Không đổi lịch sử nghiệm thu snapshot đầu thành thành công.

</details>

## Checklist nghiệm thu

- [ ] Đã xác định đúng tenant/space/source/target trong phạm vi được giao; đích của runbook là local table standard space.
- [ ] Bản cấu hình được duyệt đã liên kết được với bản triển khai dùng cho run; khóa, projection/bộ lọc và run settings có hiệu lực được ghi lại, không chỉ có ảnh draft.
- [ ] Kiểu Initial Only được hỗ trợ ở cả hai đầu; đã hiểu tác động lên đích hiện có và không dùng thao tác xóa như phép thử.
- [ ] Có baseline đọc lại được, mốc nguồn, phạm vi và người xác nhận; nếu thiếu thì ghi UNKNOWN/HOLD, không ký đủ tuyệt đối.
- [ ] Khóa đủ bảy trường theo hợp đồng, không mất số 0 đầu; count vật lý và số khóa phân biệt được báo riêng.
- [ ] Đã kiểm phạm vi ở đích và đối chiếu đa tập raw; không âm thầm lọc bỏ dòng ngoài phạm vi để làm count khớp.
- [ ] Có kết quả thiếu/thừa khóa, bản sao dư và sai thuộc tính; các cổng đạt 0 cho tập được nghiệm thu.
- [ ] Lỗi chất lượng có nhãn/khóa, lý do, chủ xử lý và baseline; quarantine chưa xử lý giữ HOLD sản phẩm sạch.
- [ ] Tổng kiểm soát tách currency, đơn vị minor units được xác nhận; dòng âm và bằng 0 vẫn được kiểm hiện diện và dấu.
- [ ] Bằng chứng run/object/partition và mốc đọc đích liên kết đúng lần chạy; metric chưa có không bị diễn giải thành 0 hay Completed.
- [ ] Kịch bản gửi lại giống hệt, xung đột payload và phục hồi một phần có kết luận riêng; không tuyên bố exactly-once từ oracle.
- [ ] Biên bản nêu PASS/HOLD/UNKNOWN đúng phạm vi; fixture C không ghi đè lịch sử A/B, không tuyên bố đã chạy SAP, không lộ bí mật và không tự cho downstream dùng dữ liệu chưa đạt.

## Ghi nhớ

Hợp đồng đối chiếu, fixture, ngưỡng PASS/HOLD và hàm quarantine/dedup trong bài là thiết kế kiểm chứng phục vụ học tập. Chúng không phải tính năng tự động được SAP bảo đảm cho mọi replication flow. Bài học hoàn tất khi người học có thể chỉ rõ **dữ liệu nào, tại mốc nào, được kiểm bằng bằng chứng nào**, và biết giữ HOLD khi chưa đủ điều kiện.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu SAP chính thức trong kho `SAP-docs/sap-datasphere`, đối chiếu ngày **17/12/2026**. Tên nút và khả năng hỗ trợ có thể thay đổi theo release, connection, object và loại space; cần kiểm tra lại trên môi trường được giao trước khi thao tác thật.

- [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): định nghĩa các loại nạp và điều kiện hỗ trợ hai đầu.
- [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): loại nạp, tác động của Delete All Before Loading và run settings.
- [Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md): Deploy/Run và phục hồi lỗi tạm thời.
- [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): quyền, run details, log và giới hạn metric.
- [Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md): metric ở cấp object/partition và thông tin retry.
- [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): khác biệt giữa pause, resume, stop và restart.
