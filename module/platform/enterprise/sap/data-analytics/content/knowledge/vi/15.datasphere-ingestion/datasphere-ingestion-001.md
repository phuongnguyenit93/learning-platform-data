# Xác minh nguồn, đích và chế độ nạp của replication flow

> **Trọng tâm bài học:** Thẩm định replication flow bằng bằng chứng về đúng nguồn, đúng đích, đúng chế độ và đúng phạm vi dữ liệu trước khi giao thiết kế tạo flow.
> **Nguyên tắc cốt lõi:** Chỉ đề xuất một chế độ khi giao khả năng source–target–object cho phép và kết quả đối chiếu theo khóa, giá trị, checkpoint, quyền đáp ứng hợp đồng; tổng tiền khớp hoặc connection đọc được không thay thế các cổng này.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập hợp đồng nạp cho một tập dòng chứng từ, bao gồm hạt dữ liệu, khóa, phạm vi và mốc đối chiếu.
- Phân biệt khả năng của loại connection với tính hợp lệ của chính source object, target object và storage type.
- Giải thích khi nào cần Initial Only, Initial and Delta hoặc Delta Only; không dùng từ “full” và “delta” như những bảo đảm về chất lượng.
- Tách kiểm tra tương thích kỹ thuật khỏi kiểm tra đầy đủ, đúng giá trị và đúng quyền.
- Dùng fixture tổng hợp và chương trình chỉ chạy trong bộ nhớ để kiểm chứng các phương án trước khi triển khai.

Đây là bài **thẩm định thiết kế đầu vào** của chương Luồng nạp Datasphere. Bài không hướng dẫn tạo connection, nhập thông tin xác thực, tạo/deploy/run flow hay thay đổi một tenant. Các tên `LAB_ERP`, `SRC_DOC_V1`, `TGT_DOC_LAB` và mã công ty trong bài đều là dữ liệu giả lập, không phải tên đối tượng SAP chuẩn.

## 1. Replication flow cần phục vụ hợp đồng dữ liệu nào?

SAP mô tả replication flow là công cụ dịch chuyển dữ liệu, còn biến đổi dữ liệu có thể được thực hiện ở bước riêng. Ba chế độ có ý nghĩa cốt lõi như sau. [SAP Learning: Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2)

| Chế độ | Dữ liệu nền lúc bắt đầu | Thay đổi tiếp theo | Loại yêu cầu cần xem xét |
|---|---|---|---|
| Initial Only, viết tắt I | Có | Không tiếp tục lấy | Một ảnh chụp dùng một lần |
| Initial and Delta, viết tắt ID | Có | Tiếp tục lấy insert, update, delete | Bản sao trạng thái cần được cập nhật |
| Delta Only, viết tắt D | Không lấy dữ liệu có sẵn | Chỉ lấy thay đổi sau khi bắt đầu | Phạm vi thay đổi mới, hoặc phương án có nền và ranh giới bàn giao đã được chứng minh |

Bảng là định nghĩa chế độ, không phải giấy chứng nhận một cặp nguồn–đích cụ thể hỗ trợ cả ba. Đặc biệt, cụm “đã có dữ liệu trong target” chưa trả lời được target có **đúng nền**, **đúng phạm vi**, **đúng thời điểm** hay không.

### 1.1. Ba câu hỏi nghiệp vụ trước một câu hỏi kỹ thuật

1. **Cần trạng thái hay cần lịch sử sự kiện?** Bảng “giá trị hiện tại của từng dòng chứng từ” khác nhật ký “mọi lần sửa dòng chứng từ”. Fixture của bài cần trạng thái hiện tại.
2. **Cần dữ liệu tại mốc nào?** Ảnh chụp S0 có thể hợp lệ cho một hồ sơ đã chốt nhưng không thay thế trạng thái S1 cho báo cáo đang vận hành.
3. **Ai được xem phạm vi nào?** Tài khoản tích hợp có thể có phạm vi sao chép lớn hơn phạm vi của một người đọc báo cáo.

Ví dụ, câu “đồng bộ dữ liệu kế toán hằng giờ” còn thiếu ít nhất: hệ thống nguồn, ledger, công ty, năm tài chính, cấp dòng, đơn vị tiền, trạng thái chứng từ, mốc chốt, độ trễ chấp nhận và người chịu trách nhiệm xác nhận số liệu. Không nên dùng một danh sách connection được hỗ trợ để điền thay các thông tin này.

### 1.2. Tách hạt dữ liệu, phạm vi nạp và phạm vi đối chiếu

Trong bài, hạt dữ liệu là **một dòng chứng từ trong một ledger của một hệ thống và client cụ thể**. Không phải một chứng từ, một công ty hay một tổng tiền.

| Lớp hợp đồng | Quy định của bài tập | Lý do tách riêng |
|---|---|---|
| Phạm vi nạp kỹ thuật | LAB_ERP, client 100, ledger 0L, công ty A100 hoặc B200 | Xác định dữ liệu được phép đi vào vùng đích giả lập |
| Phạm vi đối chiếu nghiệp vụ | Trong phạm vi kỹ thuật, năm 2026, kỳ 011, trạng thái POSTED | Chọn cùng tập dữ liệu để tính số kiểm soát |
| Phạm vi người đọc U_A | Chỉ A100 trong tập nghiệp vụ | Kiểm chứng quyền đọc hẹp hơn phạm vi nạp |
| Phạm vi người đọc U_AB | A100 và B200 trong tập nghiệp vụ | Kiểm chứng trường hợp được đọc đủ |
| Ngoài phạm vi | C300, dữ liệu không thuộc hợp đồng | Không được coi là một phần thiếu cần “nạp bù” |

Trong fixture, kỳ 011 được ghi rõ trong dữ liệu; không suy ra kỳ tài chính từ tháng dương lịch. Tiền USD và EUR giữ nguyên, không có tỷ giá và không tạo tổng hỗn hợp hai tiền tệ.

## 2. Bốn lớp tương thích phải cùng đạt

Một lỗi thường gặp là nhìn thấy loại SAP S/4HANA trong bảng hỗ trợ rồi kết luận mọi view, mọi chế độ nạp và mọi loại bảng đích đều dùng được. Cần đi qua bốn lớp bằng chứng khác nhau.

| Lớp | Câu hỏi phải trả lời | Bằng chứng thiết kế cần thu thập |
|---|---|---|
| Connection và chiều dữ liệu | Loại này được dùng làm source, target hay cả hai? | Ma trận chính thức đúng sản phẩm, đúng chiều |
| Source object | Chính object, đường trích xuất và phiên bản này có hỗ trợ chế độ yêu cầu? | Metadata được phép đọc, tài liệu điều kiện object/release |
| Target object | Storage type, schema, khóa và trạng thái hiện tại có phù hợp? | Hợp đồng target và tài liệu giới hạn tương ứng |
| Ngữ nghĩa nghiệp vụ | Phương án hợp lệ kỹ thuật có tạo đúng tập dữ liệu cần dùng? | Fixture, oracle độc lập và quy tắc nghiệm thu |

Kết luận có thể là **UNKNOWN**, không bắt buộc phải đoán PASS hoặc FAIL. Chưa xác minh phiên bản source object là UNKNOWN. Nguồn chỉ hỗ trợ I nhưng yêu cầu đã chốt cần ID là FAIL đối với phương án đó. Nguồn và đích đều hỗ trợ I, nhưng chưa biết người tiêu thụ được phép thấy công ty nào, vẫn chưa đủ điều kiện chuyển sang triển khai.

### 2.1. Lấy giao chế độ, không lấy hợp

Tài liệu SAP yêu cầu cả source và target đều hỗ trợ chế độ đã chọn. Ví dụ trong ma trận chính thức: MySQL làm nguồn chỉ có I; SFTP làm nguồn chỉ có I nhưng làm đích có I và ID; SAP HANA làm nguồn có I, ID, D nhưng làm đích có I, ID. Đây là các ví dụ đọc ma trận, chưa bao gồm mọi điều kiện object. [SAP: Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md)

Công thức quyết định thiết kế:

```text
Ứng viên chế độ
  = chế độ source cho phép
  ∩ chế độ target cho phép
  ∩ chế độ object và cấu hình cụ thể cho phép

Chế độ được đề xuất
  = một ứng viên đáp ứng mục tiêu dữ liệu
    và có đủ bằng chứng về nền, ranh giới, khóa, quyền, đối chiếu
```

Đừng lấy hợp: nguồn có D và đích có I không tạo ra một cặp hỗ trợ ID. Cũng đừng tự đổi đích chỉ để làm xuất hiện một lựa chọn, vì đổi nơi lưu dữ liệu đồng thời thay đổi hợp đồng truy cập, bảo vệ dữ liệu, kiểu dữ liệu và vận hành.

### 2.2. Datasphere vừa là nguồn vừa là đích không có nghĩa đối xứng

Với local table ở standard space, ma trận SAP còn phân biệt Delta Capture: ở phía nguồn, tắt capture chỉ cho I; bật capture cho I, ID, D. Ở phía đích, tắt capture cho I, ID; bật capture cho ID. Vì vậy, một ảnh chụp metadata “Delta Capture: On” phải ghi rõ nó thuộc **source hay target**. [SAP: Ma trận source–target và chú thích](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md)

Đối với target local repository, SAP xác định container là space hiện tại và object đích là local table; bảng disk/in-memory và bảng file có điều kiện riêng. Bảng file chỉ thuộc file space. Không coi việc đổi storage type là thay tên cho cùng một target. [SAP: SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md)

Bài tập chính chọn **nhánh thiết kế standard space, target capture tắt** để phân tích I và ID; không yêu cầu người học tắt một cấu hình thật. Nếu tài liệu tổng quan, tài liệu target cụ thể và metadata đang xét khác nhau về điều kiện của file table, dừng ở UNKNOWN, ghi đúng release/loại bảng/điều kiện và nhờ chủ sở hữu xác minh. Không chọn dòng thuận tiện nhất trong các tài liệu để tuyên bố tương thích.

### 2.3. Source ABAP: tên sản phẩm chưa phải đường trích xuất

SAP phân biệt loại source object ABAP theo phiên bản và đường trích xuất, chẳng hạn CDS, SLT và ODP. Tài liệu cũng có trường hợp hỗ trợ object không khai báo primary key với điều kiện riêng; ví dụ ODP với ID đến standard space cần khai báo khóa hợp lệ theo hướng dẫn. Vì thế, cả “không khai báo khóa thì luôn cấm delta” lẫn “tự đánh dấu cột nào đó thành khóa là xong” đều là kết luận quá mức. [SAP: SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md)

Phiếu xác minh source cần ghi tối thiểu:

- Định danh logic của hệ thống, client và release; không ghi mật khẩu hoặc token.
- Tên object được chủ sở hữu cung cấp, loại object và đường extraction.
- Tình trạng cho phép extraction, cơ chế delta áp dụng cho **chính object** và giới hạn insert/update/delete.
- Khóa được tài liệu và chủ sở hữu xác nhận; tính duy nhất, không null và ổn định trong phạm vi hợp đồng.
- Mối quan hệ giữa bản ghi được nhìn thấy dưới danh tính tích hợp với phạm vi dữ liệu được phép sao chép.
- Tham chiếu điều kiện/ghi chú SAP áp dụng, người xác nhận và điều còn chưa được chứng minh.

Đây là danh sách yêu cầu bằng chứng, không phải hướng dẫn bật extraction, thêm annotation, sửa SAP Note hay cấp quyền. Không đề xuất nâng quyền để biến một object chưa đủ điều kiện thành đối tượng có thể đọc.

## 3. Chế độ nạp phải khớp mục tiêu, không chỉ khớp danh sách hỗ trợ

### 3.1. Initial Only: đầy đủ theo phạm vi của lần nạp, không phải cập nhật mãi mãi

Trong bài, I được đề xuất cho câu hỏi: “Hãy giữ ảnh chụp S0 của tập đã thống nhất, không cần theo các sửa đổi phát sinh sau đó.” Để ảnh chụp có giá trị, hồ sơ cần ghi rõ S0 là phiên bản nào, lọc gì và thời điểm tham chiếu nào.

Các câu không tương đương:

- “Đã lấy tất cả dữ liệu **được chọn** tại S0.”
- “Đã lấy mọi chứng từ trong toàn bộ hệ thống.”
- “Đích luôn bằng nguồn hiện tại.”

Một bộ lọc bỏ B200 vẫn có thể tạo một lần I hoàn tất về kỹ thuật. Nếu hợp đồng yêu cầu A100 và B200 thì kết quả đó thiếu phạm vi, dù số dòng được đọc bằng số dòng được ghi.

### 3.2. Initial and Delta: cần nghiệm thu cả nền lẫn thay đổi

Đối với yêu cầu trạng thái hiện tại, thiết kế ID cần chứng minh hai điều độc lập:

1. **Nền đúng:** đích tại mốc nền phải đối chiếu được với nguồn tham chiếu cùng phạm vi.
2. **Tiến hóa đúng:** khi nguồn thay đổi, đích đạt trạng thái kỳ vọng tại checkpoint đối chiếu đã xác định.

Một đích đúng tại S0 không chứng minh xóa hoạt động đúng. Một đích nhận được bản ghi mới không chứng minh mọi dòng cũ đã được nạp. Bài tập cố ý chứa update, delete, insert và một dòng mới bằng không để buộc kiểm tra cả hai mặt.

Đừng diễn giải khoảng delta như cam kết “mọi dữ liệu luôn chậm đúng từng ấy phút”. SAP nêu lần đợi kế tiếp bắt đầu sau khi thay đổi của lần trước đã được sao chép xong. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Trong hồ sơ đề xuất, phân biệt ba mốc do nhóm dự án định nghĩa: thay đổi đã nằm trong phạm vi nguồn tham chiếu, thay đổi đã xuất hiện ở đích cần đọc, và lần đối chiếu đã kiểm tra chúng. Không lấy giờ mở màn hình hoặc thời gian tải báo cáo làm checkpoint dữ liệu.

### 3.3. Delta Only: một bản sao nền không tự xuất hiện

SAP cảnh báo D bỏ qua initial load, không bảo đảm nhất quán ảnh chụp nguồn–đích và có nguy cơ khoảng trống khi bàn giao từ một lần initial riêng sang delta. Dòng không thay đổi sau lúc bắt đầu sẽ không tự được bổ sung. [SAP: Run Settings, Delta Only](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

D có thể phù hợp với hợp đồng **chỉ quan tâm thay đổi kể từ một mốc** nếu cặp nguồn–đích và object thực sự hỗ trợ. Nhưng hợp đồng đó không được đổi tên thành “toàn bộ trạng thái hiện tại”.

Nếu một phương án nói “đã chép nền bằng cách khác, sau đó dùng D”, yêu cầu bằng chứng cho:

| Vấn đề bàn giao | Câu hỏi phải được trả lời |
|---|---|
| Cùng tập dữ liệu | Nền và delta có cùng source object, khóa, filter, schema và danh tính đọc không? |
| Ranh giới liên tục | Cơ chế được hỗ trợ nào bảo đảm không bỏ thay đổi giữa lúc chụp nền và bắt đầu theo dõi? |
| Giao nhau | Nếu có lặp thay đổi, cơ chế nào xử lý mà không cộng đôi hoặc lùi giá trị? |
| Dòng biến mất | Delete và thay đổi khiến dòng ra khỏi phạm vi được phản ánh thế nào? |
| Đối chiếu | Có kiểm tra theo khóa và giá trị tại một mốc chung sau bàn giao không? |

Hai dấu thời gian trùng nhau trên giấy không phải bằng chứng một cơ chế bàn giao không mất dữ liệu. Nếu chưa có bằng chứng, kết luận **không đạt yêu cầu bản sao đầy đủ**, không chạy thử trên dữ liệu thật để “xem có sao không”.

### 3.4. Trạng thái kỹ thuật không thay thế số kiểm soát

Trong monitor, SAP phân biệt Completed và Active; flow chứa ID có thể tiếp tục Active theo thiết kế. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

Vì vậy:

- Không đổi ID thành I chỉ để màn hình có chữ Completed.
- Không coi Active là bằng chứng dữ liệu ở đích đã qua checkpoint cần dùng.
- Không coi Completed là bằng chứng bộ lọc, khóa, quyền và số tiền đều đúng.
- Không cộng số records xử lý của nhiều lần delta để suy ra số dòng hiện có trong target.

Các trạng thái PASS/FAIL/UNKNOWN trong bài là **kết quả thẩm định học tập**, không phải nhãn trạng thái sản phẩm.

## 4. Hợp đồng đối tượng: khóa, schema và dữ liệu đã có ở đích

### 4.1. Khóa dòng khác khóa chứng từ

Khóa dòng trong fixture:

```text
(SOURCE_SYSTEM, CLIENT, LEDGER, COMPANY,
 FISCAL_YEAR, DOCUMENT, ITEM)
```

Khóa chứng từ dùng để đếm số chứng từ:

```text
(SOURCE_SYSTEM, CLIENT, LEDGER, COMPANY,
 FISCAL_YEAR, DOCUMENT)
```

Hai dòng R01 và R02 có chung DOCUMENT nhưng khác ITEM. Nếu bỏ ITEM khỏi khóa dòng, hai dòng hợp lệ có thể đè nhau. Nếu chỉ dùng DOCUMENT, còn có nguy cơ nhập nhằng giữa công ty, năm, client hoặc hệ thống.

Không đưa AMOUNT vào khóa để làm các phiên bản khác nhau trông thành các dòng khác nhau. PERIOD, STATUS và CURRENCY trong fixture là thuộc tính cần so sánh; không tự thêm chúng vào khóa chỉ để tránh trùng. Nếu nghiệp vụ thực tế có hạt khác, cần sửa hợp đồng và oracle trước, không chữa bằng cách loại bỏ dòng không vừa khóa.

### 4.2. Quy tắc schema là một phần tính đúng

Bảng thiết kế phải mô tả ý nghĩa cột bên cạnh kiểu dữ liệu. Với fixture:

| Trường | Quy tắc dùng trong bài | Dấu hiệu phương án sai |
|---|---|---|
| CLIENT, ITEM, PERIOD | Chuỗi, giữ số không đầu | 001 bị đổi thành 1 nhưng khóa/so sánh không được chuẩn hóa có kiểm soát |
| FISCAL_YEAR | Chuỗi bốn ký tự trong fixture | Gộp chứng từ khác năm |
| AMOUNT | Số tiền có dấu, hai chữ số thập phân trong fixture | Dùng trị tuyệt đối, làm tròn sớm hoặc đổi dấu âm |
| CURRENCY | Bắt buộc, USD hoặc EUR | Cộng hai tiền tệ thành một tổng |
| STATUS | POSTED hoặc DRAFT | Đưa DRAFT vào đối chiếu POSTED |
| SOURCE_SYSTEM | Phần của định danh nguồn | Hợp nhất trùng mã từ hai hệ thống |
| Row ID R01… | Nhãn để giảng giải | Dùng nhãn thay khóa nghiệp vụ được xác nhận |

Hai chữ số thập phân là giả định của **fixture này**, không phải quy tắc mọi currency hay mọi amount SAP. Khi chuyển sang đối tượng thực, cần hợp đồng scale, dấu, đơn vị, kiểu ngày/giờ và chuyển đổi đúng tài liệu object/target. Nếu không giữ được ý nghĩa trường, “schema tự tạo thành công” chưa phải PASS.

### 4.3. Đích đã có dữ liệu: xác định trước ngữ nghĩa thay thế

SAP mô tả với database target: tùy chọn Delete All Before Loading có thể xóa nội dung; nếu không bật, các dòng mới được chèn và dòng cùng khóa đã đổi có thể được UPSERT. Đây là hành vi cần thẩm định trước, không phải chỉ dẫn xóa bảng. [SAP: Run Settings, Delete All Before Loading](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Trong thiết kế, một phép nạp không xóa trước không tự chứng minh rằng dòng cũ không còn ở nguồn đã biến mất khỏi đích. Ví dụ target giả có R99, nguồn tham chiếu không có R99; nạp/upsert các khóa đang có ở nguồn vẫn có thể để R99 tồn tại nếu không có thao tác xóa thích hợp trong hợp đồng.

Bài không thực hiện xóa, truncate, reset hay tạo target thay thế. Khi target thật đã có dữ liệu, người thẩm định chỉ ghi nhận: có dữ liệu nào, ai sở hữu, ai được chấp thuận thay đổi, yêu cầu khôi phục và phương án được phê duyệt. Chưa có các điều đó thì không chuyển sang triển khai.

## 5. Cổng quyết định trước khi giao thiết kế tạo flow

```mermaid
flowchart TD
    A["Mục tiêu, hạt và phạm vi đã rõ?"] -->|Chưa| X["UNKNOWN: bổ sung hợp đồng"]
    A -->|Rồi| B["Được phép sao chép và phân phối phạm vi này?"]
    B -->|Không hoặc chưa rõ| Y["BLOCKED: chủ sở hữu quyền xác nhận"]
    B -->|Có bằng chứng| C["Source, target, object, release cùng cho phép chế độ?"]
    C -->|Chưa rõ| X
    C -->|Không| Z["FAIL phương án: không né bằng đổi quyền"]
    C -->|Có| D["Nền và ranh giới phù hợp mục tiêu?"]
    D -->|Không| Z
    D -->|Có| E["Fixture: khóa, giá trị, phạm vi, tiền tệ, quyền đều đạt?"]
    E -->|Không| Z
    E -->|Có| F["Đủ hồ sơ đề xuất cho bước tạo flow"]
```

Quy ước của bài:

- **PASS:** bằng chứng hiện có đáp ứng tiêu chí được nêu rõ, chỉ trong phạm vi kiểm tra đó.
- **FAIL:** có bằng chứng phương án vi phạm ít nhất một tiêu chí bắt buộc.
- **UNKNOWN:** thiếu dữ kiện để xác minh, không suy đoán thay chủ sở hữu.
- **BLOCKED:** chưa được phép thực hiện hành động hoặc truy cập cần thiết. Có thể đồng thời ghi một vấn đề kỹ thuật đã biết.

Không lấy đa số ô PASS để bù một ô bắt buộc FAIL. Một cặp nguồn–đích không hỗ trợ D thì D bị loại, dù fixture mô phỏng D không có lỗi JavaScript. Một fixture đối chiếu đúng không cấp quyền sao chép dữ liệu.

### 5.1. Ma trận đề xuất có điều kiện

Các tập chế độ dưới đây là **đầu vào giả lập để luyện suy luận**; không phải bảng chứng nhận các sản phẩm hoặc phiên bản cụ thể.

| Ca | Source cho phép | Target cho phép | Điều kiện object | Mục tiêu | Kết luận |
|---|---|---|---|---|---|
| A | I, ID, D | I, ID | Đã đủ bằng chứng giả lập | Trạng thái từ nền và tiếp tục đổi | Đề xuất ID |
| B | I | I, ID | Đã đủ bằng chứng giả lập | Như A | FAIL cho yêu cầu liên tục; I chỉ tạo snapshot |
| C | I, ID, D | I, ID, D | Đã đủ bằng chứng giả lập | Trạng thái đầy đủ nhưng target rỗng | D không đạt mục tiêu dù giao chế độ có D |
| D | I, ID, D | ID | Đã đủ bằng chứng giả lập | Snapshot một lần cần I | I bị loại bởi target; không lén đổi mục tiêu |
| E | I, ID, D | I, ID | Chưa xác minh delta object | Như A | UNKNOWN, chưa được kết luận ID dùng được |
| F | I, ID, D | I, ID | Khóa hợp lệ | Phải sao chép cả C300 nhưng chưa được phép | BLOCKED về phạm vi, không mở rộng dữ liệu |
| G | I, ID, D | I, ID, D | Đã đủ bằng chứng giả lập | Chỉ sự kiện sau mốc, không hứa snapshot | Có thể xét D, còn phải kiểm chứng hợp đồng sự kiện |

Ca D không có nghĩa “hãy dùng ID rồi tự dừng như I”. Đó là một phương án khác với điều kiện và trách nhiệm riêng, không nằm trong bằng chứng hiện tại.

## 6. Fixture RF-ELIG-01: nguồn, phạm vi và các mốc độc lập

### 6.1. Giả định và ranh giới an toàn

Fixture này hoàn toàn tổng hợp, được công bố đủ trong bài. Không kết nối SAP, không trích xuất dữ liệu khách hàng, không tạo bất kỳ đối tượng nào. Khi chạy đoạn JavaScript ở phần sau, chỉ mảng và Map trong bộ nhớ bị thay đổi.

Các giả định sau dùng để giải bài, không khẳng định môi trường SAP nào đã đạt:

- Owner đã cho phép bản sao kỹ thuật chỉ gồm A100 và B200.
- `SRC_DOC_V1` có schema và khóa như hợp đồng; tính hợp lệ sản phẩm của object thật vẫn cần kiểm chứng riêng.
- Có hai bản tham chiếu độc lập, S0 và S1. S0 trước thay đổi; S1 sau toàn bộ năm thay đổi của bài.
- Nhánh target chính là bảng trạng thái hiện tại giả lập, không phải kho lịch sử sự kiện.
- Đối chiếu tại S1 chỉ thực hiện khi giả định checkpoint đã bao phủ toàn bộ thay đổi E01–E05. Không giả định “đang Active” đồng nghĩa đã đến checkpoint đó.
- Một dòng Rxx là nhãn tiện theo dõi; source system LAB_ERP, client 100 và ledger 0L giống nhau ở mọi dòng.

### 6.2. Tập nguồn S0

AMOUNT là giá trị tiền theo CURRENCY; dấu âm được giữ nguyên. Không có chuyển đổi tiền tệ.

| Row ID | COMPANY | YEAR | PERIOD | DOCUMENT | ITEM | CURRENCY | AMOUNT | STATUS |
|---|---|---|---|---|---|---|---|---|
| R01 | A100 | 2026 | 011 | 910001 | 001 | USD | 1000.00 | POSTED |
| R02 | A100 | 2026 | 011 | 910001 | 002 | USD | -400.00 | POSTED |
| R03 | A100 | 2026 | 011 | 910002 | 001 | USD | 0.00 | POSTED |
| R04 | A100 | 2026 | 011 | 910003 | 001 | USD | 250.00 | POSTED |
| R05 | A100 | 2026 | 011 | 910004 | 001 | USD | -50.00 | POSTED |
| R06 | A100 | 2026 | 011 | 910005 | 001 | EUR | 120.00 | POSTED |
| R07 | B200 | 2026 | 011 | 920001 | 001 | USD | 700.00 | POSTED |
| R08 | B200 | 2026 | 011 | 920001 | 002 | USD | -200.00 | POSTED |
| R09 | B200 | 2026 | 011 | 920002 | 001 | EUR | 80.00 | POSTED |
| R10 | B200 | 2026 | 011 | 920003 | 001 | USD | 0.00 | POSTED |
| R11 | A100 | 2026 | 011 | 910006 | 001 | USD | 300.00 | DRAFT |
| R12 | A100 | 2026 | 010 | 910007 | 001 | USD | 999.00 | POSTED |
| R13 | A100 | 2025 | 011 | 910008 | 001 | USD | 999.00 | POSTED |
| R14 | C300 | 2026 | 011 | 930001 | 001 | USD | 777.00 | POSTED |

Nguồn tổng hợp có 14 dòng. Phạm vi kỹ thuật có 13 dòng vì không có C300. Tập đối chiếu nghiệp vụ S0 có 10 dòng vì loại thêm R11, R12, R13. Không gọi 4 dòng bị loại là “delta còn thiếu”.

Đếm chứng từ phải distinct theo khóa chứng từ đã định nghĩa, không đếm DOCUMENT của từng dòng. R01/R02 là hai dòng của một chứng từ; R07/R08 cũng vậy.

### 6.3. Năm thay đổi từ S0 sang S1

Bảng sau mô tả **ngữ nghĩa thay đổi của fixture**, không mô tả cấu trúc gói CDC thực tế của SAP. Với update/insert, cột giá trị sau thay đổi là ảnh đầy đủ của dòng theo schema đã cho.

| Event | Thao tác | Khóa được nhận biết bằng Row ID trong đề | Trạng thái sau thay đổi | Tác động số học trong phạm vi |
|---|---|---|---|---|
| E01 | Update | R04 | AMOUNT 310.00 USD; cột khác giữ nguyên | +60.00 USD |
| E02 | Delete | R05 | Không còn dòng R05 | +50.00 USD vì bỏ dòng âm |
| E03 | Insert | R15 | A100, 2026, 011, 910009, 001, USD, -110.00, POSTED | -110.00 USD |
| E04 | Update | R09 | AMOUNT 95.00 EUR; cột khác giữ nguyên | +15.00 EUR |
| E05 | Insert | R16 | B200, 2026, 011, 920004, 001, USD, 0.00, POSTED | 0.00 USD nhưng thêm dòng và chứng từ |

Mọi dòng còn lại giữ nguyên. S1 được xác định độc lập bằng: bỏ R05, thay giá trị R04/R09 và thêm R15/R16. Đừng lấy output của thuật toán nạp rồi gọi chính output đó là oracle.

Điểm gài có chủ đích: ở A100, ba thay đổi E01–E03 cộng lại bằng không; số dòng cũng không đổi. Một bản sao cũ ở S0 vẫn có thể trùng **cả số dòng lẫn tổng tiền theo currency** của A100 tại S1, dù sai ba khóa/giá trị.

## 7. Thiết kế phép đối chiếu: không dừng ở một tổng tiền

### 7.1. Thứ tự kiểm tra

1. Kiểm tra đúng manifest: phiên bản fixture, nguồn, scope, schema, checkpoint.
2. Kiểm tra tính hợp lệ từng dòng: đủ khóa, không null, đúng định dạng và đúng phạm vi.
3. Kiểm tra khóa trùng trước khi chuyển mảng thành Map. Map có thể che mất trùng do dòng sau đè dòng trước.
4. So sánh tập khóa: thiếu, thừa.
5. Với khóa chung, so sánh giá trị đã chuẩn hóa theo hợp đồng, bao gồm amount, currency, period và status.
6. Tính số dòng, số chứng từ và tổng **riêng từng currency**.
7. Áp dụng tập quyền đọc mong đợi độc lập và kiểm tra không lộ dòng ngoài quyền.

Một phép đối chiếu có thể có ba nhóm lỗi khác nhau: missing key, extra key, changed common key. Chúng không được triệt tiêu cho nhau bằng một tổng chênh lệch.

### 7.2. Vì sao tổng có dấu cần thêm phép kiểm theo khóa?

Ví dụ riêng cho A100:

```text
Chênh lệch đích so với nguồn tham chiếu S1:
R04: 250 - 310 = -60 USD
R05: còn ở đích nhưng đã bị xóa ở nguồn = -50 USD
R15: thiếu ở đích, nguồn có -110 = +110 USD

Tổng có dấu: -60 - 50 + 110 = 0 USD
Tổng độ lớn chênh lệch: 60 + 50 + 110 = 220 USD
```

Ở phép tính này, dòng vắng được quy về giá trị 0 **chỉ để biểu diễn chênh lệch**. Dòng vắng không trở thành một dòng hợp lệ trong tập dữ liệu. Missing/extra key vẫn là lỗi ngay cả khi amount bằng 0.

Tổng độ lớn 220 USD giúp nhận ra sai lệch bù trừ, nhưng nó cũng không thay thế kiểm tra khóa: nếu thiếu một dòng 0.00 USD, độ lớn chênh lệch số tiền vẫn bằng không.

### 7.3. Đối chiếu quyền không được lấy dữ liệu đích làm định nghĩa quyền

Danh sách công ty cho U_A và U_AB là oracle quyền trong bài. Không suy ra “U_A được xem công ty nào” bằng cách liệt kê công ty hiện thấy ở target. Nếu target vô tình chứa C300, cách suy ra đó sẽ hợp thức hóa lỗi.

Ở mức thiết kế, cần hai kết luận riêng:

- **Completeness kỹ thuật:** target kỹ thuật có đủ tập được phép sao chép.
- **Visibility người đọc:** mỗi người chỉ nhận đúng tập mình được phép xem.

Không được bỏ B200 khỏi target kỹ thuật chỉ để mô phỏng U_A, rồi khẳng định bản sao A100+B200 đã đầy đủ. Ngược lại, tài khoản tích hợp đọc được B200 không chứng minh U_A được phép đọc B200.

## 8. Thực hành chỉ trong bộ nhớ: oracle và các phương án sai

### 8.1. Cách sử dụng

Đọc hết đề và tự dự đoán trước khi chạy. Có thể dùng một môi trường JavaScript được phép để chạy nguyên khối mã sau. Mã không dùng thư viện, API, filesystem, SQL hoặc network; không cần và không nên nhập endpoint, thông tin đăng nhập hay nội dung SAP thật.

Phép `apply` là mô hình học tập: U/I thay thế bằng ảnh sau thay đổi; D bỏ khóa. Nó không phải bộ đọc CDC, không mô phỏng checkpoint, thứ tự phân tán hoặc bảo đảm giao nhận của connector. Thử phát lại cùng lô chỉ chứng minh tính chất của mô hình Map trong đoạn mã này.

```javascript
"use strict";

// Toàn bộ dữ liệu là tổng hợp. Mọi thay đổi chỉ ở trong bộ nhớ.
const raw = [
  "R01|A100|2026|011|910001|001|USD|1000.00|POSTED",
  "R02|A100|2026|011|910001|002|USD|-400.00|POSTED",
  "R03|A100|2026|011|910002|001|USD|0.00|POSTED",
  "R04|A100|2026|011|910003|001|USD|250.00|POSTED",
  "R05|A100|2026|011|910004|001|USD|-50.00|POSTED",
  "R06|A100|2026|011|910005|001|EUR|120.00|POSTED",
  "R07|B200|2026|011|920001|001|USD|700.00|POSTED",
  "R08|B200|2026|011|920001|002|USD|-200.00|POSTED",
  "R09|B200|2026|011|920002|001|EUR|80.00|POSTED",
  "R10|B200|2026|011|920003|001|USD|0.00|POSTED",
  "R11|A100|2026|011|910006|001|USD|300.00|DRAFT",
  "R12|A100|2026|010|910007|001|USD|999.00|POSTED",
  "R13|A100|2025|011|910008|001|USD|999.00|POSTED",
  "R14|C300|2026|011|930001|001|USD|777.00|POSTED"
];
const parse = text => {
  const [id, company, year, period, document, item,
    currency, amount, status] = text.split("|");
  return { id, source: "LAB_ERP", client: "100", ledger: "0L",
    company, year, period, document, item, currency, amount, status };
};
const S0 = raw.map(parse);
const byId = id => {
  const row = S0.find(r => r.id === id);
  if (!row) throw new Error("Unknown fixture ID: " + id);
  return { ...row };
};
const R15 = parse("R15|A100|2026|011|910009|001|USD|-110.00|POSTED");
const R16 = parse("R16|B200|2026|011|920004|001|USD|0.00|POSTED");
const events = [
  { id: "E01", op: "U", row: { ...byId("R04"), amount: "310.00" } },
  { id: "E02", op: "D", row: byId("R05") },
  { id: "E03", op: "I", row: R15 },
  { id: "E04", op: "U", row: { ...byId("R09"), amount: "95.00" } },
  { id: "E05", op: "I", row: R16 }
];

// Oracle độc lập: không tạo expected S1 bằng apply(events).
const S1 = S0.filter(r => r.id !== "R05").map(r =>
  r.id === "R04" ? { ...r, amount: "310.00" } :
  r.id === "R09" ? { ...r, amount: "95.00" } : { ...r }
).concat([{ ...R15 }, { ...R16 }]);

const technical = r => r.source === "LAB_ERP" &&
  r.client === "100" && r.ledger === "0L" &&
  ["A100", "B200"].includes(r.company);
const business = r => technical(r) && r.year === "2026" &&
  r.period === "011" && r.status === "POSTED";
const keyParts = r => [r.source, r.client, r.ledger, r.company,
  r.year, r.document, r.item];
const key = r => JSON.stringify(keyParts(r));
const documentKey = r => JSON.stringify(keyParts(r).slice(0, -1));
const cents = text => {
  if (!/^-?\d+\.\d{2}$/.test(text)) throw new Error("Invalid amount");
  const sign = text.startsWith("-") ? -1n : 1n;
  const [whole, fraction] = text.replace(/^-/, "").split(".");
  return sign * (BigInt(whole) * 100n + BigInt(fraction));
};
const money = value => {
  const sign = value < 0n ? "-" : "";
  const n = value < 0n ? -value : value;
  return sign + (n / 100n) + "." + String(n % 100n).padStart(2, "0");
};
function index(rows) {
  const result = new Map();
  for (const r of rows) {
    if (keyParts(r).some(v => typeof v !== "string" || v === "")) {
      throw new Error("Missing key");
    }
    cents(r.amount);
    if (!["USD", "EUR"].includes(r.currency)) throw new Error("Currency");
    if (result.has(key(r))) throw new Error("Duplicate key: " + r.id);
    result.set(key(r), { ...r });
  }
  return result;
}
function apply(base, changes) {
  const target = index(base);
  for (const event of changes) {
    if (event.op === "D") target.delete(key(event.row));
    else if (event.op === "U" || event.op === "I") {
      target.set(key(event.row), { ...event.row });
    } else throw new Error("Unknown fixture operation");
  }
  return [...target.values()];
}
const value = r => JSON.stringify([
  r.period, r.status, r.currency, cents(r.amount).toString()
]);
function diff(expected, actual) {
  const e = index(expected), a = index(actual);
  const missing = [], extra = [], changed = [];
  for (const [k, r] of e) {
    if (!a.has(k)) missing.push(r.id);
    else if (value(r) !== value(a.get(k))) changed.push(r.id);
  }
  for (const [k, r] of a) if (!e.has(k)) extra.push(r.id);
  return { missing: missing.sort(), extra: extra.sort(),
    changed: changed.sort() };
}
function summary(rows) {
  index(rows); // Không để tổng tiền che lỗi trùng khóa.
  const totals = new Map();
  for (const r of rows) {
    totals.set(r.currency, (totals.get(r.currency) || 0n) + cents(r.amount));
  }
  return { rows: rows.length, documents: new Set(rows.map(documentKey)).size,
    totals: Object.fromEntries([...totals].sort()
      .map(([currency, amount]) => [currency, money(amount)])) };
}
const base = S0.filter(technical);
const expected = S1.filter(business);
const changed = events.filter(e => technical(e.row));
const candidates = {
  initialAtS0: base.filter(business),
  initialAndDelta: apply(base, changed).filter(business),
  deltaOnlyEmpty: apply([], changed).filter(business),
  staleA100: S0.filter(business).filter(r => r.company === "A100")
};
for (const name of ["initialAtS0", "initialAndDelta", "deltaOnlyEmpty"]) {
  console.log(name, JSON.stringify({
    summary: summary(candidates[name]), diff: diff(expected, candidates[name])
  }));
}
console.log("expectedS0", JSON.stringify(summary(S0.filter(business))));
console.log("expectedS1", JSON.stringify(summary(expected)));
const expectedA = expected.filter(r => r.company === "A100");
console.log("A100_stale", JSON.stringify({
  old: summary(candidates.staleA100), expected: summary(expectedA),
  diff: diff(expectedA, candidates.staleA100)
}));
const replay = apply(apply(base, changed), changed).filter(business);
if (JSON.stringify(diff(expected, replay)) !==
    JSON.stringify({ missing: [], extra: [], changed: [] })) {
  throw new Error("Fixture replay mismatch");
}
for (const [user, companies] of Object.entries({
  U_A: ["A100"], U_AB: ["A100", "B200"]
})) {
  const visible = expected.filter(r => companies.includes(r.company));
  console.log(user, JSON.stringify(summary(visible)));
}
try {
  index(expected.concat([{ ...expected[0] }]));
  throw new Error("Duplicate test was not rejected");
} catch (error) {
  if (!String(error.message).startsWith("Duplicate key:")) throw error;
  console.log("duplicate_test", "REJECTED");
}
console.log("fixture_replay", "PASS_MODEL_ONLY");
```

### 8.2. Đọc kết quả đúng phạm vi

Chương trình in đối chiếu **tập nghiệp vụ** sau khi đã áp dụng phạm vi kỹ thuật. Nó không chứng minh mọi dòng kỹ thuật đều đúng nếu chỉ nhìn phần in này. Trong một hồ sơ triển khai, cần thêm đối chiếu toàn bộ tập kỹ thuật trước khi chọn lát nghiệp vụ. Để kiểm tra phần đó ngay trên fixture, có thể thay đối số trong `diff` bằng `S1.filter(technical)` và `apply(base, changed)`; vẫn chỉ làm việc trong bộ nhớ.

`index` cố ý từ chối duplicate trước khi dùng Map. Hàm `diff` so sánh đầy đủ khóa nghiệp vụ và các thuộc tính biến đổi trong schema fixture, không dùng nhãn Rxx để ghép. Nhãn chỉ dùng in lỗi dễ đọc.

Chương trình không đo độ trễ, không xác nhận release hỗ trợ extraction và không thực hiện kiểm thử phân quyền SAP. Phần U_A/U_AB chỉ kiểm tra tập quyền kỳ vọng ở mức logic. Bằng chứng runtime và cấu hình quyền thật là một bước khác cần quyền và kế hoạch riêng.

## 9. Tự đối chiếu kết quả fixture

Nên tự dự đoán các bảng sau trước khi xem đáp án.

### 9.1. Số kiểm soát chuẩn

| Tập tham chiếu nghiệp vụ | Dòng | Chứng từ | USD | EUR |
|---|---:|---:|---:|---:|
| S0, A100 | 6 | 5 | 800.00 | 120.00 |
| S0, B200 | 4 | 3 | 500.00 | 80.00 |
| S0, A100+B200 | 10 | 8 | 1300.00 | 200.00 |
| S1, A100 | 6 | 5 | 800.00 | 120.00 |
| S1, B200 | 5 | 4 | 500.00 | 95.00 |
| S1, A100+B200 | 11 | 9 | 1300.00 | 215.00 |

Giữa S0 và S1, phạm vi kỹ thuật tăng từ 13 lên 14 dòng; phạm vi nghiệp vụ tăng từ 10 lên 11 dòng. Không dùng 14 làm số dòng kỳ vọng của báo cáo POSTED năm 2026 kỳ 011.

### 9.2. Các phương án nạp khi đối chiếu với S1

| Phương án giả lập | Dòng nghiệp vụ | USD | EUR | Kết luận đối với yêu cầu trạng thái S1 |
|---|---:|---:|---:|---|
| I tại S0, không lấy thay đổi | 10 | 1300.00 | 200.00 | FAIL: trạng thái cũ |
| Nền S0 + đủ E01–E05 | 11 | 1300.00 | 215.00 | PASS fixture theo khóa và giá trị |
| D trên target rỗng, chỉ E01–E05 | 4 | 200.00 | 95.00 | FAIL: không có phần nền không đổi |
| A100 vẫn ở S0 | 6 | 800.00 | 120.00 | FAIL dù số dòng, chứng từ và tổng tiền giống A100 tại S1 |

Ở phương án D rỗng, bốn dòng có mặt là R04, R09, R15, R16. R05 không có để xóa. Bảy dòng hợp lệ tại S1 nhưng không thay đổi sau S0 bị thiếu: R01, R02, R03, R06, R07, R08, R10.

Đây là phản ví dụ ngữ nghĩa D, **không phải** một đề xuất dùng D vào standard target đã chọn. Nhánh target chính của bài không có D trong giao chế độ. Phải phân biệt “không tương thích cặp thiết kế” với “dù giả lập được, vẫn thiếu nền”.

### 9.3. Danh sách chênh lệch phải xuất hiện

| Candidate | Missing so với S1 | Extra so với S1 | Changed trên khóa chung |
|---|---|---|---|
| initialAtS0 | R15, R16 | R05 | R04, R09 |
| initialAndDelta | Không | Không | Không |
| deltaOnlyEmpty | R01, R02, R03, R06, R07, R08, R10 | Không | Không |
| staleA100, chỉ so với A100 tại S1 | R15 | R05 | R04 |

“Không changed” ở D rỗng không có nghĩa đúng. Nó chỉ có nghĩa các khóa chung đang có cùng giá trị; missing vẫn làm kết quả FAIL. Tương tự, kiểm tra tổng tiền không được loại các dòng bằng 0 trước khi so sánh.

### 9.4. Các đối chứng âm bổ sung

Thực hiện bằng biến mới hoặc tính tay, không sửa dữ liệu tham chiếu:

| Biến đổi giả lập lỗi | Dấu hiệu có thể đánh lừa | Kiểm tra bắt được |
|---|---|---|
| Bỏ R03 khỏi S0 | USD và EUR không đổi | Missing key, số dòng và số chứng từ |
| Bỏ R16 khỏi S1 | USD không đổi | Missing key và tăng trưởng dòng/chứng từ |
| Chèn thêm một bản R01 | Dữ liệu nhìn giống dòng hợp lệ | Duplicate key trước khi tạo Map |
| Dùng DOCUMENT làm khóa dòng | Số chứng từ có vẻ hợp lý | R01/R02 và R07/R08 không còn đủ dòng |
| Gắn R09 thành USD, giữ amount 95.00 | Tổng số học không có đơn vị có thể bị dùng nhầm | Currency theo khóa và tổng riêng từng currency |
| Giữ R05 sau khi đã xử lý E02 | Dữ liệu cũ vẫn có khóa hợp lệ | Extra key so với S1 |
| Target chứa C300 | Tổng doanh số có thể “đẹp hơn” | Kiểm tra phạm vi kỹ thuật và quyền |
| Áp dụng cùng lô bằng phép cộng amount | Có thể trông giống xử lý delta | Replay làm sai giá trị; hợp đồng event bị hiểu sai |

Mô hình ở đây dùng **ảnh giá trị sau thay đổi**, không phải biến động amount. Lấy 310.00 cộng thêm vào 250.00 cho R04 là sai ngữ nghĩa ngay từ đầu. Với một object thực, phải biết connector cung cấp điều gì và cơ chế đích được hỗ trợ xử lý ra sao; không suy từ ký hiệu U của fixture sang định dạng CDC thật.

## 10. Quyền đọc và phạm vi sao chép: kiểm tra hai hướng

### 10.1. Kết quả mong đợi ở S1

| Người đọc giả lập | Công ty được phép | Dòng | Chứng từ | USD | EUR |
|---|---|---:|---:|---:|---:|
| U_A | A100 | 6 | 5 | 800.00 | 120.00 |
| U_AB | A100, B200 | 11 | 9 | 1300.00 | 215.00 |

U_A thấy 6 dòng không đủ kết luận đúng quyền: cần xác nhận đó là **đúng sáu khóa của A100**, không phải sáu dòng bất kỳ trong đó có B200. U_AB thấy 6 dòng A100 là thiếu dữ liệu được phép thấy, không phải thành công vì “không lộ dữ liệu”.

Hai lỗi đối xứng cần có trong biên bản:

- **Overexposure:** người đọc nhận khóa ngoài tập được cho phép.
- **Underexposure:** người đọc thiếu khóa thuộc tập được cho phép.

Hợp đồng quyền còn cần ghi rõ ai được nhìn raw table, view trung gian, sản phẩm dữ liệu và báo cáo cuối. Bài chỉ đưa yêu cầu xác minh, không tự tạo role hoặc cơ chế bảo mật. Không mặc định các hạn chế của tài khoản nguồn tự động trở thành quy tắc row-level ở mọi đối tượng đích.

### 10.2. Bằng chứng nên dùng mà không làm lộ dữ liệu

Trong fixture có thể công bố toàn bộ dòng giả lập. Với dự án thật, biên bản thẩm định nên ưu tiên metadata không nhạy cảm, số kiểm soát theo phạm vi được phép và định danh tham chiếu có kiểm soát. Không chụp màn hình chứa credentials, không gửi raw chứng từ cho người chỉ có quyền xem tổng.

Một kết quả “source account không đọc được B200” cần được báo đúng là giới hạn hiện tại. Không yêu cầu người học đổi danh tính sang tài khoản mạnh hơn để hoàn tất bài. Chủ sở hữu phải quyết định hợp đồng dữ liệu hay phạm vi quyền nào là đúng.

## 11. Sản phẩm mẫu: hồ sơ thẩm định RF-ELIG-01

### 11.1. Từ yêu cầu đến quyết định có điều kiện

Nhóm báo cáo cần trạng thái hiện tại của các dòng POSTED năm 2026, kỳ 011, thuộc A100+B200. Đầu vào là 14 dòng S0, năm thay đổi E01–E05 và oracle S1 độc lập ở mục 6; hợp đồng kỹ thuật còn chứa DRAFT, kỳ và năm khác nhưng không chứa C300. Trong kịch bản tổng hợp, source giả định cho I, ID, D; target standard space với capture tắt cho I, ID; object giả định hợp lệ. Các giả định đó không xác nhận một tenant thật.

Chuỗi thẩm định đầu-cuối là: chốt hạt và phạm vi ở mục 1 → lấy giao chế độ ở mục 2 → chọn ID cho mục tiêu trạng thái có nền → kiểm mô hình ở mục 8 → đối chiếu S0/S1 và quyền ở mục 9–10 → lập hồ sơ bàn giao dưới đây. Kết quả mô hình: 13 dòng kỹ thuật ở nền thành 14 dòng ở S1; lát nghiệp vụ 10 thành 11 dòng, 9 chứng từ, USD 1300.00 và EUR 215.00. Kết luận logic là PASS_MODEL_ONLY khi tập khóa và giá trị cũng khớp, không chỉ các tổng này.

| Điểm phân tích thiết kế | Quyết định và lý do | Bằng chứng trong sản phẩm |
|---|---|---|
| 1. Nền và chế độ | Chọn ID thay I vì phải theo thay đổi sau S0; loại D khỏi nhánh target chính và không dùng delta để bù nền chưa có | Giao giả định là I, ID; I cũ và D rỗng đều có phản ví dụ ở mục 9 |
| 2. Hạt và số kiểm soát | Dùng đủ khóa dòng, giữ amount có dấu và tách currency; không lấy DOCUMENT hoặc tổng tiền làm định danh | R01/R02 không đè nhau; stale A100 vẫn bị phát hiện dù các tổng trùng |
| 3. Phạm vi và quyền | Giữ A100+B200 ở bản sao kỹ thuật, tách lát nghiệp vụ và quyền U_A/U_AB | U_A đúng 6 khóa A100; U_AB đủ 11 khóa; không hợp thức hóa C300 |
| 4. Bằng chứng và bàn giao | Tách kết quả fixture khỏi xác minh object/release/quyền thật để người nhận không hiểu hồ sơ là giấy phép chạy | runtime_executed=false; mọi bằng chứng thực còn thiếu được ghi UNKNOWN |

**Nhánh ngoại lệ đã xử lý:** nếu chỉ có I ở source thật, phương án liên tục FAIL, không tự đổi sang snapshot định kỳ. Nếu chưa biết release/đường extraction thì tương thích UNKNOWN; nếu chưa được phép sao chép thì hành động BLOCKED. Nếu target có dữ liệu cũ, chưa được đánh giá vòng đời hoặc chưa có phương án khôi phục được duyệt, giữ bước triển khai bị chặn thay vì xóa hoặc upsert thử. Đối chiếu không khớp bất kỳ missing/extra/changed nào thì fixture FAIL, dù số tiền bằng nhau.

### 11.2. Sản phẩm bàn giao hoàn chỉnh ở mức thiết kế

Đây là mẫu **đề xuất thiết kế**, không phải cấu hình đã triển khai. Các trường chưa có bằng chứng phải ghi UNKNOWN; không điền tên SAP chuẩn do tự đoán.

```yaml
proposal_id: RF-ELIG-01
purpose: CURRENT_STATE_FROM_BASELINE_AND_CHANGES
evidence_kind: SYNTHETIC_DESIGN_ONLY
runtime_executed: false

source:
  logical_system: LAB_ERP
  object_alias: SRC_DOC_V1
  actual_object_name: UNKNOWN
  actual_release: UNKNOWN
  extraction_path: UNKNOWN
  object_delta_eligibility: UNKNOWN

target:
  object_alias: TGT_DOC_LAB
  design_storage_branch: STANDARD_SPACE_LOCAL_TABLE
  design_delta_capture: OFF
  actual_space_and_object: UNKNOWN
  existing_data_assessed: UNKNOWN

contract:
  grain: DOCUMENT_LINE_PER_SOURCE_CLIENT_LEDGER
  technical_companies: [A100, B200]
  business_year: "2026"
  business_period: "011"
  business_status: POSTED
  currencies_kept_separate: [USD, EUR]
  baseline_reference: S0
  reconciliation_reference: S1
  covered_fixture_events: [E01, E02, E03, E04, E05]

decision:
  proposed_load_type: INITIAL_AND_DELTA
  fixture_result: PASS_MODEL_ONLY
  tenant_compatibility_result: UNKNOWN
  permission_result_in_real_system: UNKNOWN
  deployment_authorized_by_this_document: false
```

Cách đọc đúng: fixture giúp chọn và kiểm tra logic ID; các trường runtime vẫn UNKNOWN nên hồ sơ trên **chưa đủ** để tạo/run flow thật. Trong một tình huống thực đã có đủ bằng chứng, người chịu trách nhiệm mới cập nhật các trường còn thiếu và chấp thuận chuyển bước.

Nên kèm phiếu bằng chứng:

| Mục | Người chịu trách nhiệm xác minh | Nội dung phải lưu |
|---|---|---|
| Định nghĩa số liệu | Owner nghiệp vụ | Hạt, bộ lọc, trạng thái chứng từ, quy ước dấu/đơn vị |
| Source object | Owner nguồn | Release, đường extraction, khả năng delta, khóa, giới hạn |
| Target | Owner nền tảng | Space/storage/schema, dữ liệu có sẵn, vòng đời được phép |
| Quyền | Owner bảo mật và owner dữ liệu | Phạm vi sao chép và phạm vi từng consumer |
| Đối chiếu | Người kiểm thử dữ liệu | Oracle độc lập, checkpoint, missing/extra/changed và số kiểm soát |
| Quyết định cuối | Người phê duyệt thiết kế | Chế độ được chọn, lý do, điều kiện và blocker còn lại |

Không ghi secrets vào phiếu. Một dòng “connection test OK” chỉ là bằng chứng của phép test đó, không thay thế những mục còn lại.

### 11.3. Tiêu chí nghiệm thu hồ sơ mẫu

| Given | When | Then |
|---|---|---|
| S0 kỹ thuật và đủ E01–E05 tổng hợp | So trạng thái mô hình với S1 kỹ thuật độc lập | 14 khóa hợp lệ; missing, extra, changed đều rỗng |
| Lát nghiệp vụ S1 và U_A/U_AB được định nghĩa trước | Kiểm đúng tập khóa và giá trị từng người được xem | U_A đúng A100; U_AB đủ A100+B200; không có khóa ngoài quyền |
| Candidate A100 còn ở S0 | So với oracle A100 S1 | FAIL: thiếu R15, thừa R05, R04 sai amount dù tổng trùng |
| Hồ sơ thiết kế có actual_release hoặc object_delta_eligibility là UNKNOWN | Quyết định có chuyển sang tạo/run flow thật không | Chưa chuyển; owner cung cấp bằng chứng và phê duyệt ở bước riêng |

Biên bản cuối cho mẫu này là **logic ID đạt trên mô hình; điều kiện thực chưa xác minh nên chưa sẵn sàng triển khai**. Người nhận có dữ liệu, mã, oracle, kết quả kỳ vọng, quyết định thiết kế và danh sách bằng chứng còn thiếu để rà soát, không có credentials hay thao tác hệ thống thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy hợp chế độ: source chỉ có I, target có I và ID nên chọn ID | Nhầm khả năng từng đầu với khả năng của cặp; chọn một chế độ không được source hỗ trợ | Lấy giao source, target và điều kiện object; ca này chỉ còn I, nên FAIL cho yêu cầu liên tục |
| Thấy tên S/4HANA hoặc CDS là kết luận có delta | Bỏ qua release, đường extraction và điều kiện chính object; không có bằng chứng cho insert/update/delete | Ghi tên kỹ thuật và đường extraction, đối chiếu tài liệu đúng nhánh; giữ UNKNOWN khi metadata chưa đủ |
| Dùng D cho target rỗng để làm bản sao đầy đủ | D không mang phần nền không thay đổi; R01 không tự xuất hiện | Tách yêu cầu chỉ thay đổi mới khỏi trạng thái đầy đủ; kiểm nền/ranh giới và đối chiếu khóa, không chọn D trong nhánh target chính |
| Sao chép điều kiện standard space sang file space, hoặc đọc capture mà không ghi chiều | Storage và vai trò source/target khác nhau; kết luận từ một dòng ma trận có thể không áp dụng | Ghi đúng loại space, table, capture và chiều; tra cả tài liệu target, dừng UNKNOWN khi các điều kiện chưa giải quyết |
| Chỉ so tổng hoặc xóa dòng amount=0 trước khi kiểm | Sai lệch bù trừ và thiếu dòng 0 không làm tổng lệch; stale A100 vẫn có thể trông đúng | Kiểm duplicate, missing, extra, changed trước tổng; giữ R03/R16 và tính riêng USD/EUR |
| Gộp theo DOCUMENT hoặc đưa AMOUNT vào khóa | Hai item hợp lệ bị đè, hoặc update bị biến thành khóa mới để tránh phát hiện lỗi | Dùng khóa dòng đã chốt ở mục 4; tách khóa chứng từ chỉ cho distinct count, so amount như thuộc tính |
| Xem Active/Completed hoặc cộng records xử lý là chứng nhận đầy đủ | Trạng thái chạy không chứng minh scope/checkpoint; update/delete không đều thêm dòng | Nghiệm thu tập trạng thái tại checkpoint bằng oracle độc lập; giữ riêng số event và số khóa hiện có |
| Cho rằng quyền tài khoản nguồn tự đi theo dữ liệu; cắt B200 để chữa lộ quyền U_A | Trộn phạm vi sao chép với phạm vi consumer, làm hỏng dữ liệu U_AB hoặc vẫn lộ ở đối tượng khác | Giữ hợp đồng kỹ thuật A100+B200, kiểm cả over/underexposure từng consumer; giao owner xác minh lớp phân phối mà không tự cấp quyền |

## Bài thực hành

Mỗi câu cần nêu **quyết định, bằng chứng và giới hạn kết luận**, không chỉ chọn tên chế độ.

### Bài 1: Một ảnh chụp cho hồ sơ đã chốt

Yêu cầu là lưu tập S0 cho hồ sơ đối chiếu một lần. Không có yêu cầu theo sửa đổi S1. Source và target cùng hỗ trợ I và ID; object hợp lệ; đích giả lập rỗng.

- Đề xuất chế độ nào?
- Có cần so target với S1 để tuyên bố thành công cho yêu cầu này không?
- Ba thông tin nào phải gắn với ảnh chụp để không bị dùng nhầm như dữ liệu hiện tại?

### Bài 2: Nguồn chỉ hỗ trợ I

Yêu cầu đã thống nhất là bản sao đầy đủ và tiếp tục phản ánh insert, update, delete. Bằng chứng chính thức cho object đang chọn chỉ cho phép I.

- Có thể chọn ID vì target cho phép ID không?
- Nếu đề xuất thay đổi sang snapshot định kỳ, điều gì đã thay đổi trong hợp đồng?
- Kết luận về phương án hiện tại là FAIL hay UNKNOWN?

### Bài 3: Đích rỗng nhưng chọn D

Giả sử một cặp khác hỗ trợ D ở cả hai đầu. Dùng S0 và E01–E05 của bài, đích lúc đầu rỗng.

- Có bao nhiêu dòng nghiệp vụ sau năm event?
- Vì sao R01 không tự xuất hiện?
- Một số liệu tổng bằng nguồn có đủ sửa kết luận thiếu nền không?

### Bài 4: Tổng A100 không đổi

Một người báo cáo A100 tại S1: “Đã đủ 6 dòng, 5 chứng từ, 800 USD, 120 EUR, vậy không cần kiểm khóa.”

- Nêu một candidate sai vẫn thỏa cả bốn số đó.
- Chỉ rõ missing, extra và changed.
- Tính tổng độ lớn chênh lệch USD theo khóa.

### Bài 5: Chưa xác minh object

Loại connection có ID, target cũng có ID. Đội nghiệp vụ chỉ cung cấp tên một view; chưa có bằng chứng view đó được trích xuất theo đường nào và có delta phù hợp.

- Kết luận tương thích cuối cùng là gì?
- Cần yêu cầu metadata nào?
- Có được tự sửa object hoặc thêm quyền để tiếp tục không?

### Bài 6: Quyền và dữ liệu kỹ thuật

Bản sao kỹ thuật đúng A100+B200, nhưng U_A nhìn được toàn bộ 11 dòng S1. Người khác đề xuất sửa filter nạp chỉ còn A100.

- Vấn đề hiện tại là gì?
- Đề xuất đó làm hỏng điều kiện nào?
- Cần giao ai xác minh lớp phân phối thay vì sửa scope tùy tiện?

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

### Bài 1

I là phương án tự nhiên cho yêu cầu ảnh chụp một lần nếu các cổng khác đã đạt. Đối chiếu target với S0, không dùng S1 để bác một snapshot S0 được chỉ định rõ. Manifest tối thiểu phải giữ phiên bản/mốc S0, phạm vi lọc và schema/khóa; nên có owner và số kiểm soát. Không giới thiệu snapshot ấy như báo cáo hiện tại.

### Bài 2

Không. Giao chế độ không chứa ID. Phương án hiện tại FAIL đối với yêu cầu đã chốt. Snapshot định kỳ là đề xuất hợp đồng khác về độ trễ, cách thay thế trạng thái và xử lý dữ liệu đã có; cần được đánh giá và chấp thuận, không âm thầm đổi yêu cầu. Nếu chưa xác định chính object đang dùng thì mới có vấn đề UNKNOWN bổ sung.

### Bài 3

Có 4 dòng: R04, R09, R15, R16. R01 có ở S0 nhưng không thay đổi nên D không mang nó vào. Dù một tổng có tình cờ bằng nhau, missing key vẫn FAIL cho yêu cầu bản sao đầy đủ. Cặp hỗ trợ D không có nghĩa D phù hợp mục tiêu.

### Bài 4

Candidate là A100 còn nguyên S0. So với A100 tại S1: thiếu R15, thừa R05, R04 sai amount. Độ lớn chênh lệch là 220 USD. Các số tổng bằng nhau do ba sai lệch -60, -50, +110 bù trừ, không phải do dữ liệu đúng.

### Bài 5

UNKNOWN về object eligibility. Yêu cầu tên kỹ thuật chính xác, loại và đường extraction, release, bằng chứng extraction/delta, khóa và giới hạn source/target áp dụng. Không thay đổi hệ thống, thêm annotation hoặc nâng quyền trong bài thẩm định này.

### Bài 6

U_A đang overexposed: nhìn cả B200. Cắt B200 khỏi bản sao sẽ làm thiếu phạm vi kỹ thuật và làm U_AB không còn đủ dữ liệu. Cần owner bảo mật và owner đối tượng tiêu thụ xác minh lớp quyền/phân phối theo hợp đồng, không mặc định quyền nguồn đã được bảo toàn.

</details>

## Câu hỏi tự kiểm tra

1. Initial đọc 10 dòng nghiệp vụ, sau đó xử lý năm event E01–E05. Vì sao không được báo target có 15 dòng? Update và delete tác động số dòng thế nào, và phải đo các chỉ số trên tập nào?
2. Vì sao ITEM là một phần của khóa dòng fixture, còn AMOUNT không phải cách chữa lỗi trùng khóa?
3. Chưa biết release của object khác gì với chưa được phép sao chép công ty cần dùng? Cần ghi kết luận và chủ sở hữu như thế nào?
4. Mô hình U/I dùng ảnh đầy đủ sau thay đổi và ghi đè theo khóa. Có thể suy ra mọi connector đều giao event cùng định dạng và một target trạng thái luôn giữ đủ lịch sử sửa đổi không?
5. Tại sao cùng nhãn Delta Capture: On không đủ để kết luận có thể dùng I ở một local table bất kỳ?
6. Chạy fixture đúng và mô phỏng U_A chỉ thấy A100 chứng minh được điều gì, và chưa chứng minh được điều gì về quyền trên tenant?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Records xử lý không đồng nghĩa số khóa hiện có: update thay giá trị, delete bớt dòng, insert thêm dòng. Trong fixture có hai update, một delete và hai insert nên số dòng nghiệp vụ từ 10 thành 11. Số dòng, số chứng từ và tổng từng currency phải tính trên tập trạng thái ở checkpoint đang nghiệm thu.
2. R01 và R02 cùng chứng từ nhưng khác ITEM nên đều phải tồn tại. AMOUNT biến đổi khi update; đưa nó vào khóa sẽ tạo một định danh mới thay vì kiểm đúng phiên bản của cùng dòng, có thể giữ cả giá trị cũ lẫn mới.
3. Thiếu release là UNKNOWN về tương thích, cần owner nguồn cung cấp bằng chứng. Thiếu chấp thuận phạm vi là BLOCKED cho hành động sao chép, cần owner dữ liệu/quyền quyết định. Không biến thiếu dữ kiện thành FAIL chắc chắn, cũng không dùng UNKNOWN để bỏ qua quyền.
4. Không. Đó chỉ là ngữ nghĩa fixture được công bố. Connector thật có hợp đồng và cơ chế được hỗ trợ riêng; target ghi đè trạng thái hiện tại không tự thành nhật ký mọi lần sửa. Muốn lịch sử phải xác định yêu cầu và khả năng lưu giữ riêng.
5. Phải biết source hay target và standard hay file space, rồi xét object cụ thể. Ví dụ standard source capture On cho nhiều chế độ hơn standard target capture On. Không chuyển điều kiện từ một nhánh sang nhánh khác; chỗ tài liệu/metadata chưa đủ thì giữ UNKNOWN.
6. Nó chứng minh tính nhất quán của phép lọc và oracle quyền giả lập trong mã với dữ kiện đã cho. Nó không kiểm tra role, đường truy cập raw/view/report, cấu hình row-level hoặc danh tính thật; cần kế hoạch và bằng chứng runtime được cho phép ở bước riêng.

</details>

## Checklist nghiệm thu

Chỉ đánh dấu khi có bằng chứng cụ thể trong hồ sơ; mục còn thiếu phải ghi owner và điều kiện mở chặn.

- [ ] Hợp đồng ghi rõ snapshot/trạng thái/lịch sử, hạt dòng, system–client–ledger, công ty, kỳ/năm, trạng thái và checkpoint cần dùng.
- [ ] Phiếu tương thích ghi đủ chiều source–target, release và đường extraction; chế độ đề xuất thuộc giao cả hai đầu và điều kiện object.
- [ ] Nhánh đích ghi đúng standard/file space, loại local table và capture theo đúng chiều; không dùng kết luận từ nhánh khác.
- [ ] Khóa dòng đầy đủ, không null, không trùng và ổn định; distinct chứng từ dùng khóa riêng, không bỏ ITEM khi nạp.
- [ ] Quy tắc dấu, scale, chuỗi số không đầu, currency và schema có tiêu chí đối chiếu; không tạo tổng USD+EUR.
- [ ] Nền và ranh giới thay đổi có tham chiếu; không chấp nhận D rỗng như bản sao đầy đủ hoặc dùng I cũ để nghiệm thu S1.
- [ ] Oracle S0/S1 độc lập với thuật toán nạp; kiểm cả tập kỹ thuật rồi lát nghiệp vụ cùng checkpoint.
- [ ] Duplicate bị từ chối trước Map; missing/extra/changed đều rỗng cho candidate đúng, dòng amount=0 vẫn được giữ.
- [ ] Đối chứng stale A100 và D rỗng phải FAIL đúng lý do; phát lại lô chỉ được báo PASS_MODEL_ONLY, không gán bảo đảm giao nhận SAP.
- [ ] Phạm vi sao chép và tập quyền từng consumer được định nghĩa độc lập; kiểm đúng khóa cho cả overexposure lẫn underexposure.
- [ ] Dữ liệu có sẵn ở target và vòng đời thay thế có owner/phê duyệt trước bước thực thi; không xóa hoặc nạp thử để lấp UNKNOWN.
- [ ] Biên bản tách PASS fixture khỏi tương thích/quyền/runtime thật; mọi UNKNOWN/BLOCKED được giao owner, không chứa secrets hoặc cho phép deploy/run thật.

**Điểm chốt:** chế độ nạp chỉ là một phần của hợp đồng. Phương án đúng phải vừa được source–target–object hỗ trợ, vừa tạo đúng tập khóa và giá trị tại mốc cần dùng, vừa giữ đúng phạm vi quyền. Khi một cổng chưa có bằng chứng, kết quả hữu ích là một UNKNOWN có chủ sở hữu và câu hỏi cụ thể, không phải một lần chạy thử thiếu kiểm soát.

## Tài liệu tham khảo

Các liên kết sau là tài liệu sản phẩm thay đổi theo thời gian. Khi áp dụng cho hệ thống thật, đối chiếu bản hiện hành với release, loại object, storage type và cấu hình thực tế; giữ lại tham chiếu đã dùng trong hồ sơ thiết kế.

1. [Working with Replication Flows, SAP Learning](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2): định hướng sử dụng và các chế độ.
2. [Select Source and Target Connections for Replication Flows, SAP Datasphere documentation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): ma trận theo chiều và chú thích điều kiện.
3. [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-s-4hana-and-other-abap-sources-for-replication-flows-3f70579.md): loại object, release và trường hợp khóa.
4. [SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md): local table, storage và điều kiện đích.
5. [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): hành vi chế độ, delta interval và dữ liệu đã có ở đích.
6. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): diễn giải trạng thái vận hành, không thay cho đối chiếu dữ liệu.
