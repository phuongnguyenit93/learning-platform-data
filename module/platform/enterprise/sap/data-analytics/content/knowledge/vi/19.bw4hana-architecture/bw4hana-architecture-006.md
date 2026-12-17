# Kiểm tra source system và phương thức trích xuất hỗ trợ

> **Trọng tâm bài học:** Kiểm tra đúng tổ hợp nguồn, client, release, context và revision đối tượng để quyết định phương thức trích xuất nào có bằng chứng hỗ trợ cho phạm vi yêu cầu. **Nguyên tắc cốt lõi:** Tách hỗ trợ theo tài liệu, bằng chứng đối tượng, chấp thuận sử dụng và kiểm chứng dữ liệu; không biến khả năng chưa biết hoặc kết quả fixture offline thành xác nhận vận hành SAP.

## Mục tiêu học tập

- Lập hồ sơ kiểm kê có đủ danh tính nguồn–đích–đối tượng, mode, scope và bằng chứng áp dụng.
- Phân biệt truy cập ảo, full và delta, đồng thời chỉ ra điều mỗi loại bằng chứng chưa chứng minh.
- Phân loại bảy hồ sơ tổng hợp A–G thành đủ điều kiện offline, từ chối mode/release hoặc giữ lại vì thiếu bằng chứng/quyền.
- Tính số dòng và tổng riêng VND, USD từ baseline100 qua ảnh sau, xóa và replay tới watermark106.
- Kiểm chứng toàn bộ khóa và thuộc tính với snapshot độc lập, phát hiện sai bù trừ dù COUNT và SUM vẫn khớp.
- Viết biên bản bàn giao nêu rõ điều kiện đạt, ngoại lệ, bằng chứng còn thiếu và giới hạn chưa kiểm tra runtime.

Một mô hình BW/4HANA có thể đúng khóa, đúng phép cộng và đúng tầng lưu trữ nhưng vẫn nhận thiếu dữ liệu nếu nhóm chọn sai nguồn hoặc giả định sai khả năng trích xuất. Câu hỏi cần trả lời trước khi thiết kế luồng không phải là “SAP có hỗ trợ ODP không?”, mà là: **đối tượng nào, trên phiên bản nguồn nào, qua phương thức nào, được phép cung cấp chế độ dữ liệu nào cho đích đã chọn?**

Bài này thuộc kiến trúc BW/4HANA trong phạm vi SAP Data Analytics. Đầu ra là một hồ sơ kiểm tra năng lực có bằng chứng, một quyết định full/delta có điều kiện và một đối chiếu chứng từ trên dữ liệu giả lập. Hồ sơ ấy giúp báo cáo, kế hoạch hay sản phẩm dữ liệu ở lớp trên không biến “đọc được một lần” thành lời hứa “đã đầy đủ và cập nhật đúng”.

## 1. Phạm vi: kiểm tra hồ sơ, không khảo sát hệ thống thật

Toàn bộ ví dụ là dữ liệu tổng hợp trong bộ nhớ. Các tên nguồn, đối tượng, release, mã bằng chứng, chứng từ và dấu mốc đều do bài học đặt ra. Không tên nào là địa chỉ, tài khoản, extractor thật hay xác nhận tương thích của SAP. Không cần hệ thống SAP để làm bài.

Người học chỉ thực hiện ba việc: phân loại bằng chứng đã được cung cấp hợp lệ, đánh giá điều kiện theo hợp đồng giả lập và tính lại kết quả dữ liệu. Không kết nối, dò nguồn, liệt kê đối tượng từ máy chủ, thử quyền, xin thông tin đăng nhập, kích hoạt đối tượng, thay annotation, tạo subscription hay chạy một tải dữ liệu thật. Các tác vụ đó nằm ngoài bài này.

Nếu áp dụng cách suy nghĩ vào dự án, chỉ dùng hồ sơ mà chủ hệ thống đã cho phép chia sẻ cho đúng mục đích. Thiếu bằng chứng thì ghi rõ thiếu, giao câu hỏi cho người có trách nhiệm trong quy trình được phê duyệt; không tự đi tìm một đường truy cập khác. Một kết quả offline tốt không mở rộng quyền truy cập và không chứng minh hệ thống vận hành thành công.

### 1.1. Bốn kết luận cần tách rời

| Loại kết luận | Ý nghĩa | Điều nó không chứng minh |
|---|---|---|
| Tài liệu có mô tả năng lực | Có một cơ chế được SAP mô tả trong phạm vi tài liệu | Đối tượng bất kỳ trên mọi phiên bản đều dùng được |
| Hồ sơ đối tượng phù hợp | Bản metadata được cho phép cung cấp khớp định danh, revision và phạm vi | Tài khoản thực tế đã có quyền hoặc kết nối đã hoạt động |
| Hợp đồng dữ liệu được chấp nhận | Khóa, ảnh thay đổi, xóa, đơn vị và mốc đối chiếu đã xác định | Mọi dữ liệu nguồn đã được thu thập đầy đủ |
| Kiểm tra fixture đạt | Thuật toán minh họa cho kết quả mong đợi trên bộ dữ liệu hữu hạn | Một lần chạy SAP, một phép đo hiệu năng hoặc chứng nhận production |

Bốn dòng không thay thế nhau. Một đường truyền có thể hoạt động mà sai đối tượng; một đối tượng có thể được mô tả là delta-capable nhưng thiếu hợp đồng xóa; một phép đối chiếu có thể khớp trên phạm vi nhỏ nhưng không nói gì về các company code chưa được đưa vào phạm vi.

### 1.2. Điều kiện đầu vào của bài

Người học cần hiểu một dòng chứng từ có khóa và số tiền, phân biệt tập bản ghi hiện tại với lịch sử thay đổi, đọc được bảng và mã JavaScript cơ bản. Không yêu cầu biết thao tác quản trị BW. Bài không hướng dẫn cấu hình nguồn hay triển khai mô hình đích.

Khi kết thúc, người học phải giải thích được vì sao một chế độ được chấp nhận hoặc bị giữ lại, chỉ ra bằng chứng còn thiếu và chứng minh kết quả cuối theo từng khóa, từng tiền tệ. Không dùng câu “tài liệu nói hỗ trợ SAP” làm kết luận cuối cùng.

## 2. Cơ sở chính thức và giới hạn suy luận

Các đoạn dưới là cơ sở sản phẩm, tóm tắt từ nguồn chính thức của SAP. Những bảng quyết định, mã `LAB_*`, mã lỗi và quy tắc fixture ở phần sau là thiết kế học tập của bài, không phải trạng thái hoặc giao diện chuẩn SAP. Khi nguồn tài liệu có nhiều phiên bản, phải chọn bản khớp landscape thật trước khi dùng để ra quyết định dự án.

### 2.1. Acquisition không luôn có nghĩa là sao chép

SAP phân biệt truy cập ảo với việc tạo bản sao dữ liệu bền vững. Vì vậy, cần ghi riêng mục tiêu “đọc theo yêu cầu” và mục tiêu “lưu dữ liệu vào kho”; việc một nguồn dùng được cho một mục tiêu không tự xác nhận mục tiêu còn lại. Đây là lý do hồ sơ bài này có cả cột mục đích lẫn chế độ nhận dữ liệu. [SAP Learning: Comparing Data Provisioning Options in SAP BW/4HANA](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/comparing-data-provisioning-options-in-sap-bw-4hana).

### 2.2. Source system type không phải tên sản phẩm nguồn

SAP liệt kê các nhóm source system trong BW/4HANA, trong đó có SAP HANA, ODP và File. Trong nhánh ODP, các nguồn SAP khác nhau tham gia qua framework và ngữ cảnh tương ứng. Từ góc nhìn kiểm kê, “SAP S/4HANA” chưa đủ để xác định đường cung cấp dữ liệu; phải ghi loại source system và đối tượng liên quan. [SAP Learning: Identifying SAP BW/4HANA Source Systems and Their Use Cases](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-sap-bw-4hana-source-systems-and-their-use-cases).

### 2.3. Nhánh SAP extractor cần bằng chứng riêng của provider

Tài liệu SAP mô tả ODP_SAP với context SAPI cho SAP extractors. DataSource dùng làm ODP provider phải đáp ứng điều kiện release tương ứng; một số DataSource có giới hạn hoặc đã được thay thế. Bởi vậy không thể lấy tên một extractor từng tồn tại trong landscape cũ để bảo đảm nó vẫn được hỗ trợ sau thay đổi nguồn. Metadata khả dụng phía đích cũng là một vấn đề khác với dữ liệu đã tải. [SAP Learning: Using ODP_SAP DataSources](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/using-odp-sap-datasources).

### 2.4. CDS dùng được trong báo cáo chưa đủ để xác nhận extraction

SAP mô tả ODP_CDS với context ABAP_CDS. Điều kiện annotation và phiên bản liên quan tới khả năng extraction; bật extraction không tự chứng minh có delta. Tài liệu cũng phân biệt delta do BW quản lý với cơ chế delta của CDS; BW-local managed delta không hỗ trợ phát hiện xóa. Các điều kiện cụ thể phải được kiểm tra cho cơ chế định dùng, không suy ra từ tên view hoặc một trường thời gian. [SAP Learning: Loading Data Using ABAP CDS Views](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views).

### 2.5. “Có delta” chưa mô tả đầy đủ nội dung thay đổi

Theo SAP, delta process là thuộc tính mô tả cách dữ liệu được chuyển; nó không tự giải thích cách ứng dụng xác định thay đổi. Ảnh sau, ảnh trước, giá trị cộng thêm, xóa và yêu cầu thứ tự có tác động khác nhau tới cách cập nhật đích. Vì thế hồ sơ cần hợp đồng ảnh thay đổi, không chỉ một ô delta bằng “có”. [SAP Learning: Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties).

### 2.6. Phân biệt đường tiêu thụ CDS

SAP trình bày các kịch bản khác nhau như query trên transient provider và truy cập ảo thông qua Open ODS View. Đây không phải một kịch bản duy nhất chỉ khác tên gọi. Khi một nhóm đưa bằng chứng “query đang đọc view”, cần xác định đúng kịch bản đó trước khi xem xét nó có liên quan tới yêu cầu extraction sang BW/4HANA hay không. [SAP Learning: Using ABAP CDS Views Related to SAP BW/4HANA Context](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/using-abap-cds-views-related-to-sap-bw-4hana-context).

## 3. Đơn vị kiểm tra: một tổ hợp có danh tính đầy đủ

Một dòng kiểm kê nên đại diện cho một tổ hợp cụ thể, không đại diện cho cả landscape. Trong bài này, tổ hợp tối thiểu gồm:

```text
Nguồn logic + client + release nguồn + release đích
+ loại/context + tên đối tượng + revision đối tượng
+ mục đích sử dụng + phạm vi dữ liệu + chế độ yêu cầu
```

Đây là mẫu quản lý bằng chứng do bài học đề xuất, không phải cú pháp tên source system của SAP. Các tổ chức có thể có mã định danh khác, nhưng không nên bỏ mất yếu tố khiến hai hồ sơ có ý nghĩa khác nhau.

### 3.1. Tên hiển thị không đủ làm danh tính

Giả sử hai hồ sơ đều có nhãn “Finance S4”. Một hồ sơ dành cho client 100, một hồ sơ dành cho client 200. Nếu chỉ lưu nhãn, một kết quả kiểm tra ở client 100 có thể bị dùng nhầm cho client 200. Tương tự, cùng một đối tượng có thể có hai revision, trong đó revision mới thay đổi khóa hoặc loại ảnh delta.

Lưu alias đã được phép dùng thay cho hostname. Hồ sơ học tập không cần biết endpoint. Điều cần bảo toàn là liên hệ giữa quyết định và đúng nguồn logic, đúng phạm vi, đúng bản đối tượng. Không đưa bí mật kết nối vào bảng kiểm kê.

| Thành phần | Ví dụ hoàn toàn giả lập | Sai lầm nếu bỏ qua |
|---|---|---|
| Source alias | `LAB_S4_A` | Trộn kết quả từ hai nguồn có cùng số chứng từ |
| Client | `100` | Dùng bằng chứng của client khác |
| Source release token | `SRC_R7` | Áp dụng kết luận của một bản nguồn cho bản khác |
| Target release token | `TGT_R3` | Bỏ qua thay đổi phía BW đích |
| Context | `ABAP_CDS` | Nhầm loại đối tượng và đường extraction |
| Object | `LAB_I_INVOICE` | Dùng bằng chứng của một view gần giống tên |
| Object revision | `rev3` | Không phát hiện hợp đồng đã đổi |
| Purpose | `PERSIST_CURRENT_STATE` | Nhầm xem báo cáo với xây tập dữ liệu bền vững |
| Scope | client 100, năm 2026, công ty 1000 và 2000 | Cho rằng một phân vùng đại diện cho toàn bộ nguồn |
| Requested mode | `FULL` hoặc `DELTA` | Coi tải full thành công là bằng chứng cho delta |

`SRC_R7` và `TGT_R3` không phải release SAP có thật. Không thay chúng bằng release sản phẩm đoán từ trí nhớ. Bài giữ token giả để tránh tạo một ma trận tương thích không có căn cứ.

### 3.2. Thông tin phiên bản phải đủ để tra tài liệu đúng

Trong dự án, “nguồn là S/4HANA” thường còn quá rộng. Hồ sơ cần nhận diện bản sản phẩm, hình thức cung cấp và mức cập nhật mà chủ hệ thống xác nhận có liên quan; phía đích cũng cần bản BW/4HANA phù hợp. Đối tượng do khách hàng thay đổi cần revision hoặc một định danh artifact bất biến.

Không đặt một con số minimum version chung cho mọi extractor, CDS và cơ chế delta. Nếu một tài liệu mô tả điều kiện nền tảng, điều đó không thay thế tài liệu đối tượng. Nếu chủ hệ thống chỉ cung cấp tên sản phẩm nhưng thiếu mức cập nhật cần thiết, quyết định đúng là chưa đủ bằng chứng, không phải tự chọn phiên bản gần nhất.

### 3.3. Bằng chứng có cùng tên nhưng khác đối tượng

Một ảnh metadata có thể được chụp trước một thay đổi. Nó có thể còn đúng về tên nhưng sai về revision. Cách kiểm tra hữu ích là buộc bằng chứng mang cùng tuple định danh với ứng viên. Nếu không khớp thì giữ lại để làm rõ, dù tất cả ô “full”, “delta” trên ảnh đều có dấu tích.

Cũng cần ghi người chịu trách nhiệm và mốc rà soát. “Đã xem năm ngoái” không tương đương “còn đúng sau nâng cấp”. Không quy định một tuổi bằng chứng phổ quát theo ngày; mốc cần xem lại phụ thuộc thay đổi sản phẩm, đối tượng, phạm vi và chính sách dự án. Trong fixture, `EPOCH_1` chỉ là nhãn đợt hồ sơ để kiểm tra khớp nhau, không mô phỏng thời gian SAP.

## 4. Hồ sơ năng lực gồm ba lớp bằng chứng

Một hồ sơ có thể ngắn nhưng phải truy ngược được. Đề xuất tách ba lớp dưới đây để tránh dùng một tài liệu cho mọi kết luận.

| Lớp | Cần trả lời | Một dạng bằng chứng hợp lệ trong quy trình được phép | Không thay thế được |
|---|---|---|---|
| Hỗ trợ theo tài liệu | Cơ chế và đối tượng có nằm trong phạm vi được mô tả không? | Tham chiếu SAP đúng sản phẩm, phiên bản, mục, giới hạn | Metadata của landscape cụ thể |
| Đối tượng trong hồ sơ nguồn/đích | Định danh, revision, mode và trường dữ liệu đang được xác nhận là gì? | Artifact hoặc bản xuất metadata do chủ hệ thống cung cấp hợp lệ | Quyền truy cập và chấp thuận sử dụng |
| Quyền và phạm vi sử dụng | Nhóm nào được dùng dữ liệu nào, vì mục tiêu nào? | Phê duyệt của người có trách nhiệm theo quy trình tổ chức | Hỗ trợ kỹ thuật của extractor |

Trong bài, cả ba lớp đều được thay bằng thẻ hồ sơ tổng hợp đã có sẵn. Chúng chỉ cho phép tính toán offline trên dữ liệu giả. Không có thẻ nào được xem là giấy phép truy cập landscape SAP.

### 4.1. Phân biệt “không” và “chưa biết”

Dùng ba giá trị cho năng lực: `true`, `false`, `null`.

- `true`: hồ sơ đang xét xác nhận năng lực trong đúng tuple và phạm vi.
- `false`: hồ sơ đang xét xác nhận không có năng lực đó trong phạm vi này.
- `null`: chưa đủ bằng chứng để kết luận, hoặc bằng chứng không khớp.

Hai trường hợp cuối cùng có thể đều không được dùng cho yêu cầu hiện tại, nhưng việc tiếp theo khác nhau. `false` đòi hỏi thay đổi yêu cầu hoặc chọn phương án đã được xem xét khác. `null` đòi hỏi bổ sung bằng chứng, không nên ghi thành một hạn chế sản phẩm đã được SAP xác nhận.

Một bảng chỉ có “yes/no” dễ khiến ô trống bị hiểu thành “no”, hoặc tệ hơn bị điền “yes” vì phần mềm thường hỗ trợ. Hãy để sự thiếu chắc chắn hiện lên trong kết luận.

### 4.2. Trạng thái quyết định của bài

| Mã quy ước học tập | Khi nào dùng | Hành động tiếp theo trên hồ sơ |
|---|---|---|
| `ELIGIBLE_OFFLINE` | Đủ hồ sơ giả lập cho chế độ đã yêu cầu | Được chạy tính toán fixture, chưa xác nhận runtime |
| `REJECT_MODE` | Hồ sơ khớp nhưng mode yêu cầu được ghi là không hỗ trợ | Không đổi nhãn full thành delta để vượt điều kiện |
| `REJECT_NOT_RELEASED` | Hồ sơ khớp ghi provider không được release trong ca này | Giữ quyết định từ chối cho ca đang xét |
| `HOLD_EVIDENCE` | Thiếu, cũ theo đợt rà soát, sai tuple hoặc năng lực chưa biết | Nêu chính xác bằng chứng cần bổ sung |
| `HOLD_AUTHORIZATION` | Không có chấp thuận phù hợp cho phạm vi yêu cầu | Không sử dụng dữ liệu nguồn; chỉ xử lý bộ giả lập được cho phép |

Các mã trên không phải mã thông báo của BW/4HANA. Chúng là cách làm cho người học chứng minh quyết định có thể lặp lại. Thứ tự kiểm tra ưu tiên quyền và bằng chứng trước khi xét mode; vì thế một hồ sơ thiếu quyền không được “hợp thức hóa” bằng việc có tài liệu hỗ trợ kỹ thuật.

## 5. Hỏi đúng về full, delta và sự đầy đủ

### 5.1. Full là đầy đủ trong phạm vi nào?

Trong hợp đồng học tập này, full snapshot là tập trạng thái hiện tại hoàn chỉnh của **phạm vi đã khai báo**, tại một watermark đã khai báo. Từ “hoàn chỉnh” là điều kiện hợp đồng fixture, không phải bảo đảm tự động của mọi chế độ full trong SAP.

Một tập có 5 dòng chưa chắc đầy đủ nếu báo cáo nguồn cho cùng phạm vi có 6 dòng. Ngược lại, 5 dòng có thể đúng nếu dòng thứ sáu đã bị xóa trước watermark và hợp đồng yêu cầu trạng thái hiện tại. Cần thống nhất phạm vi, mốc so sánh và ý nghĩa dữ liệu trước khi đếm.

Hãy ghi rõ full được dùng để dựng baseline, thay thế một phân vùng trạng thái hiện tại hay chỉ bổ sung một tập được chọn. Không tùy tiện suy ra “không thấy khóa trong file mới” đồng nghĩa “được xóa khóa đó khỏi kho”. Điều này chỉ được làm nếu file là snapshot hoàn chỉnh của đúng phân vùng và mục tiêu cho phép thay thế.

### 5.2. Delta cần nhiều hơn một cờ

Đối với bất kỳ hợp đồng thay đổi nào, cần trả lời các câu hỏi sau bằng hồ sơ, không đoán từ tên trường:

1. Dữ liệu ban đầu được thiết lập theo cách nào, và mốc bắt đầu của thay đổi là gì?
2. Thay đổi là trạng thái mới, phần chênh lệch, cặp ảnh trước/sau hay cách biểu diễn khác?
3. Khóa nào nhận diện cùng một dòng nghiệp vụ qua các lần thay đổi?
4. Xóa vật lý, hủy nghiệp vụ và lưu trữ dữ liệu cũ được phân biệt ra sao?
5. Thứ tự nào cần được bảo toàn trong và giữa các gói?
6. Làm thế nào nhận diện việc giao lại cùng một thay đổi?
7. Có bằng chứng gì về phần dữ liệu đã nhận đủ tới mốc đối chiếu?
8. Đích xử lý được hợp đồng ấy không, hay cần một bước chuyển đổi đã được thiết kế?

Không có đáp án chung cho mọi nguồn. Fixture dưới đây cố ý chọn một hợp đồng nhỏ: ảnh sau cho upsert, thông điệp xóa riêng, sequence liên tục giả lập và mã sự kiện ổn định. Không được gán hợp đồng này cho mọi provider ODP.

### 5.3. Những câu dễ bị đánh đồng

| Phát biểu | Kết luận hợp lệ | Kết luận không hợp lệ |
|---|---|---|
| “Có trường LastChangedAt” | Có một trường mang ý nghĩa cần kiểm tra | Nguồn đã bảo đảm bắt đủ insert/update/delete |
| “View dùng được trong một query” | Có bằng chứng cho kịch bản query được nêu | View đã được hỗ trợ cho extraction delta |
| “Tải full trước đây chạy xong” | Có một kết quả của lần tải đó nếu bằng chứng đầy đủ | Delta đã được hỗ trợ và mọi lần sau sẽ đúng |
| “Có cơ chế CDC trong sản phẩm” | Cần kiểm tra điều kiện cho đối tượng cụ thể | Mọi join và mọi revision của view đều hợp lệ |
| “Gói không có bản ghi” | Gói đang xét có 0 bản ghi | Chắc chắn không có thay đổi trong toàn bộ phạm vi |
| “Đếm dòng và tổng tiền khớp” | Hai chỉ số tổng hợp khớp | Mọi khóa và thuộc tính đều đúng |

Bảng này là nguyên tắc đánh giá bằng chứng. Nó không tuyên bố rằng một sản phẩm cụ thể có hoặc không có năng lực ở một release cụ thể.

## 6. Mẫu kiểm kê có thể bàn giao

Mẫu sau dành cho một ứng viên. Trong thực tế có thể lưu trong công cụ quản lý hồ sơ được tổ chức phê duyệt. Bài chỉ biểu diễn bằng văn bản, không yêu cầu tạo công cụ hay hệ thống mới.

```text
Candidate ID:
Business purpose:
Source alias / client:
Source product / release / update level:
Target product / release / update level:
Source system type / ODP context, nếu có:
Exact object ID / object type / revision:
Requested mode: FULL | DELTA | VIRTUAL_ACCESS
Key / grain / scope:
Document evidence: title, version, section, applicability, limitation
Object evidence: artifact ID, tuple, observation/review marker
Full eligibility: true | false | unknown
Delta eligibility: true | false | unknown
Delta mechanism / image semantics / delete handling / ordering:
Initial-state boundary / reconciliation watermark:
Amount unit / currency / sign convention:
Authorization evidence / purpose / audience:
Decision / reason / unresolved evidence / owner:
Runtime validation: NOT_PERFORMED
```

Không điền hostname, bí mật kết nối hay nội dung chứng từ thật vào hồ sơ học tập. Nếu một trường không áp dụng, ghi lý do; nếu chưa biết, ghi “chưa biết”. Một câu trả lời trống không thể phân biệt hai tình huống này.

### 6.1. Ví dụ một ghi chú quyết định tốt

“Ứng viên A, revision rev3, source token SRC_R7, target token TGT_R3 và client 100 khớp thẻ SYN-A trong EPOCH_1. Thẻ giả lập cho phép FULL và DELTA cho phép tính offline. Hợp đồng DELTA là AFTER_IMAGE_WITH_DELETE, baseline ở 100 và kết thúc ở 106. Được tiếp tục đối chiếu fixture; chưa có xác nhận runtime SAP và không được dùng kết luận này cho client 200.”

Điểm mạnh không nằm ở câu chữ dài. Ghi chú có danh tính, bằng chứng, phạm vi, điều kiện, kết luận và điều chưa được kiểm chứng. Nếu đổi một yếu tố, người đọc biết phần nào phải xem lại.

### 6.2. Ví dụ một ghi chú không đủ

“ODP hỗ trợ delta nên chọn delta cho finance.”

Ghi chú này thiếu đối tượng, phiên bản, context, phạm vi, quyền, ảnh thay đổi và mốc đối chiếu. Không thể biết cần bổ sung gì hoặc kết luận đã hết hiệu lực khi nào. Không sửa bằng cách thêm một đường dẫn tài liệu chung ở cuối.

### 6.3. Sơ đồ cổng kiểm tra hồ sơ và dữ liệu

Sơ đồ mô tả quy trình học tập trên các thẻ đã cung cấp, không phải luồng gọi API hay hướng dẫn kết nối. Nhánh giữ lại và từ chối phải được ghi thành kết quả rõ ràng; chỉ nhánh đủ điều kiện mới đi tiếp tới phép tính fixture.

```mermaid
flowchart TD
  A["Yêu cầu có tuple, mode và scope"] --> B{"Có chấp thuận đúng phạm vi?"}
  B -->|Không| C["HOLD_AUTHORIZATION: không dùng dữ liệu nguồn"]
  B -->|Có| D{"Bằng chứng đủ và khớp tuple?"}
  D -->|Không| E["HOLD_EVIDENCE: ghi bằng chứng còn thiếu"]
  D -->|Có| F{"Provider được release trong hồ sơ?"}
  F -->|Chưa biết| E
  F -->|Không| G["REJECT_NOT_RELEASED"]
  F -->|Có| H{"Năng lực của mode yêu cầu?"}
  H -->|Chưa biết| E
  H -->|False| I["REJECT_MODE"]
  H -->|True| J["ELIGIBLE_OFFLINE: chốt hợp đồng fixture"]
  J --> K["Baseline100 và sự kiện101 tới106"]
  K --> L{"Scope, replay, sequence và boundary hợp lệ?"}
  L -->|Không| M["Từ chối batch, giữ nguyên đầu vào"]
  L -->|Có| N["So toàn dòng với snapshot106 độc lập"]
  N --> O{"Khóa, currency và amount đều khớp?"}
  O -->|Không| P["Chưa nghiệm thu đối chiếu"]
  O -->|Có| Q["Biên bản đạt offline, runtime chưa xác nhận"]
```

Nhánh `False` và nhánh “Chưa biết” cố ý khác nhau: một nhánh có bằng chứng từ chối mode trong phạm vi đã xét, nhánh kia chưa đủ căn cứ kết luận năng lực. Không đổi nhánh bằng cách thử truy cập hệ thống thật.

## 7. Bộ hồ sơ tổng hợp để ra quyết định

Tình huống học tập dưới đây tự chứa, với trọn bộ fixture độc lập. Các mã `SYN-*` dưới đây là thẻ học tập, không phải SAP Note, không phải tài liệu thật và không phải kết quả quan sát hệ thống. Mọi phép tính chỉ nằm trên các hằng số trong bài.

Mặc định của bảng: purpose `PERSIST_CURRENT_STATE`, đợt hồ sơ `EPOCH_1`, source `LAB_S4_A`, client `100`, source release `SRC_R7`, target release `TGT_R3`. Cột bằng chứng phải khớp toàn bộ tuple, không chỉ mã ứng viên.

| Ứng viên | Đối tượng và context trong hồ sơ giả lập | Released | Full | Delta | Tình trạng bằng chứng hoặc quyền |
|---|---|---:|---:|---:|---|
| A | `LAB_I_INVOICE`, `ABAP_CDS`, `rev3` | true | true | true | SYN-A khớp tuple; được phép dùng fixture |
| B | `LAB_I_BALANCE_FULL`, `ABAP_CDS`, `rev1` | true | true | false | SYN-B khớp tuple; được phép dùng fixture |
| C | `LAB_EXT_OLD`, `SAPI`, `rev2` | false | true | true | SYN-C khớp, nhưng ghi không được release trong ca này |
| D | `LAB_I_INVOICE`, `ABAP_CDS`, `rev4` | true | true | true | SYN-D chỉ xác nhận `rev3`, không xác nhận `rev4` |
| E | `LAB_I_INVOICE`, `ABAP_CDS`, `rev3`, client `200` | true | true | true | SYN-E khớp metadata nhưng không có chấp thuận phạm vi |
| F | `LAB_I_INVOICE`, `ABAP_CDS`, `rev3`, nguồn `SRC_R8` | true | true | true | SYN-F chỉ xác nhận nguồn `SRC_R7` |
| G | `LAB_I_PENDING`, `ABAP_CDS`, `rev1` | true | true | null | SYN-G chưa xác nhận delta; full đã được ghi rõ |

Cột Released ở C không có nghĩa mọi extractor có tên tương tự bị SAP ngừng hỗ trợ. Đó là dữ kiện của một đối tượng giả trong một hồ sơ giả. Tương tự, dòng A không phải bằng chứng bất kỳ CDS invoice thật nào có delta.

### 7.1. Quyết định cần nhận được

| Yêu cầu | Kết luận | Lý do có thể kiểm tra lại |
|---|---|---|
| A FULL | `ELIGIBLE_OFFLINE` | Quyền, tuple và full đều đạt theo SYN-A |
| A DELTA | `ELIGIBLE_OFFLINE` | Quyền, tuple và delta đều đạt theo SYN-A |
| B FULL | `ELIGIBLE_OFFLINE` | Full được xác nhận |
| B DELTA | `REJECT_MODE` | Delta được ghi rõ là false |
| C FULL | `REJECT_NOT_RELEASED` | Điều kiện release không đạt, dù cột full là true |
| D DELTA | `HOLD_EVIDENCE` | Revision của ứng viên khác bằng chứng |
| E DELTA | `HOLD_AUTHORIZATION` | Thiếu chấp thuận cho client 200 |
| F DELTA | `HOLD_EVIDENCE` | Release nguồn không khớp bằng chứng |
| G DELTA | `HOLD_EVIDENCE` | Delta là chưa biết, không phải false |

Đổi yêu cầu G thành FULL sẽ cho phép kiểm tra fixture full theo hồ sơ giả lập. Điều đó không lấp được ô delta của G. Tách quyết định theo từng mode giúp tránh việc một dấu tích chung che khuất điều kiện còn thiếu.

## 8. Hợp đồng dữ liệu của ứng viên A

Từ đây chỉ dùng ứng viên A để đối chiếu. Các ứng viên khác là ca kiểm tra quyết định; không cộng dữ liệu của chúng vào A.

| Thuộc tính | Quy ước fixture |
|---|---|
| Mục tiêu | Tập trạng thái hiện tại của các dòng chứng từ tổng hợp |
| Source / client | `LAB_S4_A` / `100` |
| Năm | `2026` |
| Company | `1000`, `2000` |
| Khóa đầy đủ | source, client, company, year, document, item |
| Số tiền | Số nguyên có dấu, đơn vị mô phỏng gắn với currency |
| Currency | `VND` hoặc `USD`; tuyệt đối không cộng gộp hai đơn vị |
| Baseline | Snapshot hoàn chỉnh giả lập ở sequence `100` |
| Delta | `UPSERT` mang ảnh sau; `DELETE` chỉ mang khóa |
| Thứ tự | Sequence sự kiện mới liên tục từ 101 tới 106 |
| Giao lại | Cùng eventId, cùng toàn bộ payload thì bỏ qua lần giao lại |
| Xung đột | Cùng eventId nhưng khác payload thì từ chối cả batch |
| Đích tính toán | Map trạng thái trong bộ nhớ, không phải aDSO runtime |
| Đối chiếu | So khóa, thuộc tính và số tiền với snapshot cuối độc lập ở 106 |

Sequence ở đây là quy ước nhân tạo để có thể thử ca thiếu sự kiện một cách tất định. Nó không phải ODQ request ID, TSN, delta token hay cam kết rằng sequence của SAP luôn tăng liền nhau. `UPSERT` và `DELETE` cũng là nhãn fixture, không phải ánh xạ mặc định tới `0RECORDMODE`.

Không có chuyển đổi tiền tệ, tỷ giá, lượng scale hoặc phép nhân theo số chữ số thập phân trong fixture. Các số chỉ là đơn vị mô phỏng. Khi đối chiếu dữ liệu thật, đơn vị lưu, đơn vị hiển thị và quy tắc dấu phải do hợp đồng thật xác nhận.

### 8.1. Baseline tại 100

Mọi dòng đều có source `LAB_S4_A`, client `100`, year `2026`, item `10`.

| Company | Document | Item | Currency | Amount |
|---|---|---|---|---:|
| 1000 | 8101 | 10 | VND | 1000 |
| 1000 | 8102 | 10 | VND | 600 |
| 1000 | 8103 | 10 | VND | -100 |
| 1000 | 8104 | 10 | USD | 200 |
| 2000 | 8101 | 10 | VND | 80 |

Có 5 khóa. Tổng riêng theo đơn vị: VND = 1000 + 600 − 100 + 80 = **1580**; USD = **200**. Hai dòng document 8101 thuộc hai company khác nhau; nếu bỏ company khỏi khóa sẽ làm mất một dòng hợp lệ.

Dòng âm 8103 không tự mang nghĩa “thông điệp xóa”. Nó đang là một bản ghi hợp lệ trong trạng thái ban đầu. Xóa bản ghi âm này ở ca sau làm tổng VND tăng 100, không giảm 100. Đây là lý do phải hiểu hợp đồng trước khi cộng số.

### 8.2. Batch thay đổi ở 101 đến 106

| Event ID | Seq | Thao tác | Company / Document | Nội dung ảnh sau hoặc khóa | Thay đổi net theo đơn vị |
|---|---:|---|---|---|---:|
| EV101 | 101 | UPSERT | 1000 / 8101 | VND 1200 | +200 VND |
| EV102 | 102 | UPSERT | 1000 / 8102 | VND 550 | -50 VND |
| EV103 | 103 | DELETE | 1000 / 8103 | Chỉ khóa | +100 VND |
| EV104 | 104 | UPSERT | 1000 / 8105 | VND 300 | +300 VND |
| EV105 | 105 | UPSERT | 1000 / 8104 | USD 230 | +30 USD |
| EV106 | 106 | UPSERT | 2000 / 8101 | VND 70 | -10 VND |
| EV102 | 102 | UPSERT, giao lại | 1000 / 8102 | Y hệt payload EV102 đã nhận | 0 |

Có 7 lần giao trong batch nhưng chỉ 6 sự kiện duy nhất. Lần EV102 ở cuối không phải một cập nhật mới quay ngược thời gian. Theo hợp đồng fixture, nó là bản giao lại có cùng ID và nội dung, được nhận diện trước bước xét sequence mới.

Không cộng trực tiếp 1200, 550, 300, 230 và 70 vào baseline. Đây là ảnh sau, không phải lượng tăng thêm. Phải thay giá trị hiện tại ở đúng khóa. Trường hợp giá trị cộng thêm sẽ cần một hợp đồng và thuật toán khác, không được dùng hàm trong bài bằng cách đổi nhãn.

### 8.3. Snapshot độc lập tại 106

| Company | Document | Item | Currency | Amount |
|---|---|---|---|---:|
| 1000 | 8101 | 10 | VND | 1200 |
| 1000 | 8102 | 10 | VND | 550 |
| 1000 | 8104 | 10 | USD | 230 |
| 1000 | 8105 | 10 | VND | 300 |
| 2000 | 8101 | 10 | VND | 70 |

Có 5 khóa, không còn 1000/8103 và có thêm 1000/8105. Tổng VND = 1200 + 550 + 300 + 70 = **2120**; USD = **230**. Kiểm tra cầu nối VND: 1580 + 200 − 50 + 100 + 300 − 10 = **2120**. USD: 200 + 30 = **230**.

Snapshot cuối được khai báo trực tiếp, không được tạo bằng chính hàm áp dụng delta rồi coi là đáp án độc lập. Trong môi trường thật, hai đường so sánh còn phải khớp watermark, filter và độ trễ; bài này chốt cả hai ở 106 để loại sự mơ hồ về thời điểm.

## 9. Quy tắc xử lý offline và kiểm soát sai lệch

### 9.1. Quyết định năng lực trước, đối chiếu dữ liệu sau

Không chạy phần delta của A bằng cách chọn B hoặc bỏ qua kết luận từ chối. Việc mã minh họa có thể xử lý một mảng sự kiện không chứng minh rằng nguồn B có quyền hoặc khả năng cung cấp mảng đó. Cổng năng lực và thuật toán cập nhật dữ liệu giải quyết hai câu hỏi khác nhau.

Trong ứng dụng học tập, chỉ gọi hàm delta sau khi A DELTA là `ELIGIBLE_OFFLINE`. Với D, F hoặc G, cần sửa hồ sơ bằng chứng theo quy trình bài tập chứ không sửa dữ liệu để làm bài kiểm tra qua. Với E, không thay client 200 thành 100 rồi giữ nguyên nhãn quyết định.

### 9.2. Tính nguyên tử của một batch giả lập

Hàm delta tạo bản sao trạng thái rồi mới xử lý. Nếu gặp gap, sự kiện sai scope hoặc xung đột payload, hàm ném lỗi trước khi trả kết quả. Caller vẫn giữ nguyên baseline. Đây là thuộc tính của hàm minh họa, không phải mô tả cơ chế transaction của BW/4HANA.

Giả sử batch có 5 sự kiện đầu đúng và sự kiện cuối sai. Nếu sửa trực tiếp trạng thái đầu vào, người đọc có thể nhận một trạng thái “nửa batch” rồi đối chiếu như đã hoàn tất. Cách làm bản sao giúp bài tập phát hiện sai mà không vô tình công nhận một kết quả dở dang.

### 9.3. Bản giao lại và bản cập nhật mới

Hai sự kiện có cùng business key không nhất thiết là trùng. EV101 cập nhật một khóa; một sự kiện mới ở sequence khác có thể tiếp tục cập nhật khóa đó. Ngược lại, EV102 giao lại có cùng eventId và toàn bộ payload nên không được tính lần nữa.

Trong fixture, eventId là danh tính sự kiện, còn bộ sáu trường là danh tính dòng nghiệp vụ. Không thay thế eventId bằng business key để chống trùng. Nếu làm vậy, lần cập nhật hợp lệ thứ hai cho cùng một dòng sẽ bị bỏ mất.

### 9.4. Full snapshot không được nối thêm tùy tiện

Hàm full của bài dùng snapshot hoàn chỉnh để dựng lại trạng thái trong đúng scope. Nếu snapshot thiếu điều kiện `complete=true`, hàm từ chối. Không được dùng một tập đã lọc một company để thay toàn bộ hai company.

Nếu chỉ nối baseline và snapshot cuối thành 10 dòng rồi SUM, VND sẽ thành **3700**, USD thành **430**. Đó là cộng hai trạng thái chứ không phải cập nhật trạng thái. Nếu chỉ đếm số chứng từ khác nhau mà bỏ company, sai lệch còn có thể bị che bởi khóa không đầy đủ.

## 10. Mã kiểm chứng thuần bộ nhớ

Khối JavaScript dưới đây tự chứa toàn bộ hồ sơ và dữ liệu. Nó không import thư viện, không đọc file, không sử dụng mạng, không có kết nối SAP và không ghi ra hệ thống. Có thể đọc và tính bằng tay; khi thực thi trong trình JavaScript phù hợp, kết quả chỉ là phép kiểm tra fixture.

Các nhãn lỗi là quy ước bài học. Không tìm chúng trong log SAP. Đầu vào chỉ là hằng số đáng tin cậy trong khối mã; đây không phải thư viện xử lý dữ liệu production hoặc một đề xuất thay thế cơ chế delta của sản phẩm.

```javascript
// OFFLINE_FIXTURE_BW006: no imports, no network, no files, no SAP runtime.
let checks = 0;
function assert(ok, label) {
  if (!ok) throw new Error('ASSERT:' + label);
  checks += 1;
}
const copy = x => JSON.parse(JSON.stringify(x));
const tupleFields = [
  'source', 'client', 'sourceRelease', 'targetRelease',
  'context', 'object', 'revision'
];
const baseTuple = {
  source: 'LAB_S4_A', client: '100', sourceRelease: 'SRC_R7',
  targetRelease: 'TGT_R3', context: 'ABAP_CDS',
  object: 'LAB_I_INVOICE', revision: 'rev3'
};
function card(id, patch = {}, capability = {}) {
  const tuple = {...baseTuple, ...patch};
  return {
    id, tuple, authorized: true, reviewEpoch: 'EPOCH_1',
    evidence: {
      id: 'SYN-' + id, tuple: copy(tuple), epoch: 'EPOCH_1',
      documentPresent: true, objectEvidencePresent: true,
      released: true, full: true, delta: true, ...capability
    }
  };
}
const A = card('A');
const B = card('B', {object: 'LAB_I_BALANCE_FULL', revision: 'rev1'},
  {delta: false});
const C = card('C', {context: 'SAPI', object: 'LAB_EXT_OLD', revision: 'rev2'},
  {released: false});
const D = card('D', {revision: 'rev4'});
D.evidence.tuple.revision = 'rev3';
const E = card('E', {client: '200'});
E.authorized = false;
const F = card('F', {sourceRelease: 'SRC_R8'});
F.evidence.tuple.sourceRelease = 'SRC_R7';
const G = card('G', {object: 'LAB_I_PENDING', revision: 'rev1'}, {delta: null});
function decide(candidate, mode) {
  if (!['FULL', 'DELTA'].includes(mode)) throw new Error('BAD_MODE');
  if (candidate.authorized !== true) return 'HOLD_AUTHORIZATION';
  const e = candidate.evidence;
  if (!e || !e.documentPresent || !e.objectEvidencePresent ||
      e.epoch !== candidate.reviewEpoch ||
      !tupleFields.every(k => e.tuple[k] === candidate.tuple[k])) {
    return 'HOLD_EVIDENCE';
  }
  if (e.released === false) return 'REJECT_NOT_RELEASED';
  if (e.released !== true) return 'HOLD_EVIDENCE';
  const capability = e[mode.toLowerCase()];
  if (capability === false) return 'REJECT_MODE';
  if (capability !== true) return 'HOLD_EVIDENCE';
  return 'ELIGIBLE_OFFLINE';
}
const decisions = [
  [A, 'FULL', 'ELIGIBLE_OFFLINE'], [A, 'DELTA', 'ELIGIBLE_OFFLINE'],
  [B, 'FULL', 'ELIGIBLE_OFFLINE'], [B, 'DELTA', 'REJECT_MODE'],
  [C, 'FULL', 'REJECT_NOT_RELEASED'], [D, 'DELTA', 'HOLD_EVIDENCE'],
  [E, 'DELTA', 'HOLD_AUTHORIZATION'], [F, 'DELTA', 'HOLD_EVIDENCE'],
  [G, 'DELTA', 'HOLD_EVIDENCE']
];
for (const [c, mode, expected] of decisions) {
  assert(decide(c, mode) === expected, c.id + ':' + mode);
}
const scope = {
  source: 'LAB_S4_A', client: '100', year: '2026',
  companies: ['1000', '2000']
};
function row(company, document, currency, amount) {
  return {
    source: scope.source, client: scope.client, company,
    year: scope.year, document, item: '10', currency, amount
  };
}
function key(r) {
  return JSON.stringify([
    r.source, r.client, r.company, r.year, r.document, r.item
  ]);
}
function inScope(r) {
  return r.source === scope.source && r.client === scope.client &&
    r.year === scope.year && scope.companies.includes(r.company) &&
    typeof r.document === 'string' && typeof r.item === 'string';
}
function validRow(r) {
  return inScope(r) && ['VND', 'USD'].includes(r.currency) &&
    Number.isSafeInteger(r.amount);
}
const baseline = [
  row('1000', '8101', 'VND', 1000), row('1000', '8102', 'VND', 600),
  row('1000', '8103', 'VND', -100), row('1000', '8104', 'USD', 200),
  row('2000', '8101', 'VND', 80)
];
const expectedFinal = [
  row('1000', '8101', 'VND', 1200), row('1000', '8102', 'VND', 550),
  row('1000', '8104', 'USD', 230), row('1000', '8105', 'VND', 300),
  row('2000', '8101', 'VND', 70)
];
const fullScopeId = 'LAB_S4_A|100|2026|1000,2000';
function replaceFull(rows, manifest) {
  if (manifest.complete !== true || manifest.scopeId !== fullScopeId ||
      !Number.isSafeInteger(manifest.watermark)) throw new Error('FULL_MANIFEST');
  const state = new Map();
  for (const r of rows) {
    if (!validRow(r)) throw new Error('ROW_SCOPE_OR_VALUE');
    if (state.has(key(r))) throw new Error('DUPLICATE_FULL_KEY');
    state.set(key(r), copy(r));
  }
  return {state, seen: new Map(), lastSeq: manifest.watermark};
}
const manifest100 = {complete: true, scopeId: fullScopeId, watermark: 100};
const manifest106 = {complete: true, scopeId: fullScopeId, watermark: 106};
const initial = replaceFull(baseline, manifest100);
const keyOnly = r => {
  const {currency, amount, ...k} = r;
  return k;
};
const uniqueEvents = [
  {id: 'EV101', seq: 101, op: 'UPSERT', row: row('1000', '8101', 'VND', 1200)},
  {id: 'EV102', seq: 102, op: 'UPSERT', row: row('1000', '8102', 'VND', 550)},
  {id: 'EV103', seq: 103, op: 'DELETE', row: keyOnly(baseline[2])},
  {id: 'EV104', seq: 104, op: 'UPSERT', row: row('1000', '8105', 'VND', 300)},
  {id: 'EV105', seq: 105, op: 'UPSERT', row: row('1000', '8104', 'USD', 230)},
  {id: 'EV106', seq: 106, op: 'UPSERT', row: row('2000', '8101', 'VND', 70)}
];
const delivered = [...copy(uniqueEvents), copy(uniqueEvents[1])];
function applyDelta(prior, events, endSeq) {
  const state = new Map([...prior.state].map(([k, v]) => [k, copy(v)]));
  const seen = new Map(prior.seen);
  let lastSeq = prior.lastSeq;
  let replays = 0;
  for (const event of events) {
    if (typeof event.id !== 'string' || !event.id ||
        !Number.isSafeInteger(event.seq)) throw new Error('BAD_EVENT');
    const payload = JSON.stringify(event); // fixed literal field order in fixture
    if (seen.has(event.id)) {
      if (seen.get(event.id) !== payload) throw new Error('EVENT_ID_CONFLICT');
      replays += 1;
      continue;
    }
    if (event.seq <= lastSeq) throw new Error('OUT_OF_ORDER');
    if (event.seq !== lastSeq + 1) throw new Error('DELTA_GAP');
    if (!inScope(event.row)) throw new Error('ROW_SCOPE_OR_VALUE');
    const k = key(event.row);
    if (event.op === 'UPSERT') {
      if (!validRow(event.row)) throw new Error('ROW_SCOPE_OR_VALUE');
      state.set(k, copy(event.row));
    } else if (event.op === 'DELETE') {
      if ('amount' in event.row || 'currency' in event.row || !state.has(k)) {
        throw new Error('BAD_DELETE');
      }
      state.delete(k);
    } else {
      throw new Error('BAD_OPERATION');
    }
    seen.set(event.id, payload);
    lastSeq = event.seq;
  }
  if (lastSeq !== endSeq) throw new Error('END_WATERMARK');
  return {state, seen, lastSeq, replays};
}
function totals(rows) {
  const t = {VND: 0, USD: 0};
  for (const r of rows) t[r.currency] += r.amount;
  return t;
}
function signature(state) {
  return JSON.stringify([...state.values()].map(r => [
    key(r), r.currency, r.amount
  ]).sort((a, b) => a[0].localeCompare(b[0])));
}
function expectError(fn, code) {
  let message = '';
  try { fn(); } catch (e) { message = e.message; }
  assert(message === code, 'negative:' + code);
}
assert(decide(A, 'DELTA') === 'ELIGIBLE_OFFLINE', 'delta gate');
const result = applyDelta(initial, delivered, 106);
const finalByFull = replaceFull(expectedFinal, manifest106);
assert(result.state.size === 5, 'final row count');
assert(signature(result.state) === signature(finalByFull.state), 'all rows equal');
assert(JSON.stringify(totals(baseline)) === '{"VND":1580,"USD":200}', 'baseline');
assert(JSON.stringify(totals([...result.state.values()])) ===
  '{"VND":2120,"USD":230}', 'final totals');
assert(result.replays === 1 && result.seen.size === 6, 'replay identity');
assert(initial.lastSeq === 100 && initial.state.size === 5 &&
  signature(initial.state) === signature(replaceFull(baseline, manifest100).state),
  'input not mutated');
const again = applyDelta(result, delivered, 106);
assert(signature(again.state) === signature(result.state) && again.replays === 7,
  'same complete batch replay is inert');
const secondFull = replaceFull(expectedFinal, manifest106);
assert(signature(secondFull.state) === signature(finalByFull.state), 'full repeat');
expectError(() => applyDelta(initial,
  delivered.filter(e => e.id !== 'EV103'), 106), 'DELTA_GAP');
const collision = [...copy(delivered), copy(uniqueEvents[1])];
collision[collision.length - 1].row.amount = 999;
expectError(() => applyDelta(initial, collision, 106), 'EVENT_ID_CONFLICT');
const wrongOrder = copy(uniqueEvents);
[wrongOrder[1], wrongOrder[2]] = [wrongOrder[2], wrongOrder[1]];
expectError(() => applyDelta(initial, wrongOrder, 106), 'DELTA_GAP');
expectError(() => applyDelta(initial, uniqueEvents.slice(0, 5), 106),
  'END_WATERMARK');
expectError(() => replaceFull(expectedFinal, {...manifest106, complete: false}),
  'FULL_MANIFEST');
expectError(() => replaceFull([...expectedFinal, expectedFinal[0]], manifest106),
  'DUPLICATE_FULL_KEY');
const outside = copy(uniqueEvents);
outside[0].row.client = '200';
expectError(() => applyDelta(initial, outside, 106), 'ROW_SCOPE_OR_VALUE');
const backwards = copy(uniqueEvents);
backwards[0].seq = 100;
expectError(() => applyDelta(initial, backwards, 106), 'OUT_OF_ORDER');
const badSameTotals = copy(expectedFinal);
badSameTotals[0].amount -= 10;
badSameTotals[1].amount += 10;
const badFull = replaceFull(badSameTotals, manifest106);
assert(JSON.stringify(totals(badSameTotals)) ===
  JSON.stringify(totals(expectedFinal)), 'negative keeps totals');
assert(signature(badFull.state) !== signature(finalByFull.state),
  'row comparison catches offsetting errors');
assert(JSON.stringify(totals([...baseline, ...expectedFinal])) ===
  '{"VND":3700,"USD":430}', 'wrong append is not current state');
console.log(JSON.stringify({
  fixture: 'BW006', runtime: 'OFFLINE_ONLY', checks,
  decisions: decisions.map(([c, mode]) => [c.id, mode, decide(c, mode)]),
  baselineRows: baseline.length, delivered: delivered.length,
  uniqueEvents: result.seen.size, replays: result.replays,
  finalRows: result.state.size, lastSeq: result.lastSeq,
  totals: totals([...result.state.values()])
}, null, 2));
```

### 10.1. Vì sao so sánh cả dòng?

Hàm `signature` so khóa đầy đủ, currency và amount. Hai dòng 8101 và 8102 có thể lần lượt sai -10 và +10; tổng VND vẫn là 2120 và số dòng vẫn là 5. Ca `badSameTotals` chủ động tạo sai lệch bù trừ để chứng minh rằng hai chỉ số tổng hợp không đủ.

Trong dữ liệu nhiều thuộc tính hơn, cần thêm các trường có ý nghĩa vào phép so. Không dùng chữ ký của fixture làm hàm băm bảo mật hoặc checksum sản phẩm. Bài dùng JSON đã sắp xếp để nhìn rõ phép so, không phát biểu về thuật toán digest hay khả năng chống va chạm.

### 10.2. Giới hạn có chủ ý của mã

Mã không mô phỏng concurrency, partition, request package, retention, lỗi hạ tầng hoặc một protocol delta thật. Tính so sánh payload bằng `JSON.stringify` dựa vào thứ tự trường cố định của các literal đã cung cấp; không phải cách chuẩn hóa JSON tổng quát cho dữ liệu bên ngoài. `replaceFull` tạo trạng thái mới và xóa sổ theo dõi event của mô hình giả; không dùng nó để đổi baseline giữa hai batch thật khi chưa có thiết kế riêng.

Các kiểm tra scope chỉ là điều kiện của fixture, không thay thế phân quyền SAP. `authorized=true` là dữ kiện được đặt trong bài, không phải kết quả thử tài khoản. Số sự kiện liên tục là một tiên đề nhỏ để thử gap, không phải lời khuyên tự suy đoán gap của nguồn thật bằng phép cộng 1.

## 11. Cách đọc kết quả thay vì chỉ nhìn chữ PASS

Kết quả cần có runtime `OFFLINE_ONLY`, 5 dòng cuối, 7 lần giao, 6 event duy nhất, 1 replay, watermark 106, VND 2120 và USD 230. Số `checks` được mã đếm từ các điều kiện thực sự chạy; nếu thêm hoặc bớt assertion, số đó đổi mà không thay đổi đáp án nghiệp vụ.

Kết luận có ý nghĩa là: dưới đúng hồ sơ SYN-A và hợp đồng fixture, áp dụng delta cho baseline tạo ra tập trạng thái bằng snapshot cuối được khai báo độc lập. Các ca phá hợp đồng đã được từ chối theo mã mong đợi. Không kết luận “delta SAP đã chạy thành công”, “kết nối tốt”, “quyền đầy đủ” hoặc “extractor production được hỗ trợ”.

### 11.1. Đối chiếu theo tầng

| Tầng kiểm tra | Kỳ vọng | Sai lệch giúp phát hiện |
|---|---|---|
| Hồ sơ năng lực | A DELTA được tiếp tục offline | Sai mode, sai release, thiếu quyền |
| Phạm vi | Chỉ source, client, năm và company đã khai báo | Dữ liệu lẫn client hoặc phân vùng |
| Hợp đồng sự kiện | 6 event mới đúng thứ tự, 1 giao lại | Thiếu event, sai thứ tự, xung đột ID |
| Trạng thái khóa | 5 khóa, mất 8103/1000, thêm 8105/1000 | Cộng sai ảnh sau hoặc bỏ xử lý xóa |
| Tổng theo đơn vị | VND 2120; USD 230 | Sai dấu, sai giá trị, cộng lẫn đơn vị |
| Toàn dòng | Mọi khóa, currency, amount khớp snapshot 106 | Sai bù trừ làm tổng vẫn đúng |
| Tuyên bố kết quả | Chỉ kiểm tra offline | Nhầm kiểm chứng fixture với xác nhận runtime |

### 11.2. Không thay watermark bằng thời gian chạy chương trình

Baseline100 và snapshot106 là hai mốc logic do dữ liệu giả quy định. Thời điểm người học chạy mã không liên quan đến mốc đó. Nếu chạy bài vào ngày khác, đáp án vẫn phải giữ nguyên.

Trong một hồ sơ thực, cần so hai tập cùng mốc nghiệp vụ hoặc giải thích phần thay đổi nằm giữa hai mốc. Không thể nhìn một báo cáo nguồn hiện tại rồi so với dữ liệu đã chốt cũ và kết luận extractor bị mất dữ liệu chỉ vì hai tổng khác nhau. Ngược lại, không được quy mọi chênh lệch cho “độ trễ” nếu không có bằng chứng về boundary.

## Sản phẩm mẫu: hồ sơ lựa chọn và đối chiếu đầu-cuối

### Bối cảnh và đầu vào đã chốt

Nhóm phân tích giả lập cần tập trạng thái hiện tại cho dòng chứng từ năm 2026, hai company 1000 và 2000 của source `LAB_S4_A`, client `100`. Yêu cầu dùng DELTA sau baseline100, không xây lịch sử nhiều phiên bản. Đầu vào là thẻ SYN-A/EPOCH_1 và tuple ở mục 7, hợp đồng mục 8, baseline 5 dòng, batch 7 lần giao và snapshot106 được khai báo độc lập. Các hồ sơ B–G là ca quyết định riêng, không bổ sung dữ liệu vào A.

Chuỗi xử lý hoàn chỉnh là: chốt tuple và quyền trong thẻ → đối chiếu mode/release theo hồ sơ → chốt khóa, ảnh sau, xóa và watermark → dựng baseline100 → kiểm tra rồi áp dụng batch trên bản sao → đối chiếu từng dòng với snapshot106 → lập biên bản có giới hạn kết luận. Mã mục 10 là phần thực thi fixture của sản phẩm; biên bản dưới đây là phần bàn giao, không cần kết nối nguồn.

### Năm lựa chọn thiết kế và lý do

| Lựa chọn | Vì sao chọn trong ca này | Điều sẽ sai nếu bỏ qua |
|---|---|---|
| Gắn quyết định với tuple bất biến và mode DELTA | SYN-A chỉ có giá trị cho đúng nguồn, client, release và revision | Bằng chứng rev3 bị dùng cho rev4 hoặc full bị coi là delta |
| Dùng khóa sáu thành phần, có company | Hai company cùng có document8101 hợp lệ | Một dòng bị ghi đè dù tổng đếm có thể khó nhận ra |
| UPSERT thay ảnh sau, DELETE bỏ khóa hiện tại | Hợp đồng xác định trạng thái mới chứ không phải số cộng thêm | Cộng 1200 lần nữa hoặc xóa dòng âm sai chiều |
| Chống giao lại theo eventId và toàn payload trước khi xét sequence mới | EV102 cuối batch là cùng sự kiện đã nhận, không phải cập nhật mới | Replay bị cộng thêm hoặc bản xung đột bị bỏ qua như hợp lệ |
| Dùng snapshot độc lập cùng watermark và so toàn dòng | Tổng đúng có thể che sai bù trừ theo hai khóa | Hai dòng lệch -10/+10 vẫn được nghiệm thu nhầm |

### Biên bản đầu ra hoàn chỉnh

```text
Artifact: BW006-A-OFFLINE; owner giả lập: Finance Data Steward.
Identity: LAB_S4_A / 100 / SRC_R7 / TGT_R3 / ABAP_CDS / LAB_I_INVOICE / rev3.
Evidence: SYN-A / EPOCH_1; chấp thuận chỉ cho fixture tổng hợp đã cấp.
Purpose: PERSIST_CURRENT_STATE; requested mode: DELTA.
Decision: ELIGIBLE_OFFLINE; không phải quyết định triển khai.
Scope: năm2026; company1000,2000; item10 theo dữ kiện các dòng mẫu.
Key: source, client, company, year, document, item.
Contract: ảnh sau UPSERT; DELETE bằng khóa; eventId+payload cho replay.
Start: baseline100 hoàn chỉnh; 5 khóa; VND1580 và USD200, đơn vị mô phỏng.
Batch: 7 lần giao; 6 sự kiện mới101–106; 1 replay EV102 không đổi trạng thái.
End: watermark106; 5 khóa; VND2120 và USD230; không cộng lẫn tiền tệ.
Reconciliation: toàn khóa/currency/amount khớp snapshot106 khai báo độc lập.
Boundary tests: gap, xung đột, sai thứ tự/scope, manifest thiếu bị từ chối.
Limit: chưa xác nhận hỗ trợ landscape thật, quyền, kết nối, tải hoặc hiệu năng SAP.
```

Biên bản không coi item10 là quy tắc nghiệp vụ toàn nguồn: đó là giá trị có trong fixture. Nếu đổi client, revision, scope hay mode, phải đánh giá hồ sơ tương ứng, không sửa một dòng biên bản rồi kế thừa kết luận A.

### Nhánh ngoại lệ và tiêu chí chấp nhận

| Ca | Given | When | Then |
|---|---|---|---|
| A đủ hồ sơ | SYN-A khớp tuple, có quyền fixture và delta=true | Đánh giá A DELTA | `ELIGIBLE_OFFLINE`; chỉ mở phép tính fixture |
| Thiếu bằng chứng | D là rev4, thẻ vẫn rev3 | Đánh giá D DELTA | `HOLD_EVIDENCE`; ghi cần artifact đúng rev4, không kết luận rev4 thiếu hỗ trợ |
| Thiếu chấp thuận | E là client200 chưa có chấp thuận | Đánh giá E DELTA | `HOLD_AUTHORIZATION`; không dùng A để thay quyền của E |
| Giao lại hợp lệ | EV102 đã được ghi nhận với payload gốc | Nhận EV102 giống hệt cuối batch | Bỏ qua thay đổi trạng thái; có 1 replay, 6 event duy nhất |
| Thiếu sự kiện | Đầu vào vẫn là baseline100 | Bỏ EV103 rồi nhận EV104 | `DELTA_GAP`; không trả kết quả nửa batch, baseline đầu vào giữ nguyên |
| Tổng đúng nhưng dòng sai | Hai dòng cuối lệch -10 và +10, tổng vẫn khớp | Đối chiếu toàn dòng với snapshot106 | Không nghiệm thu vì khóa8101/1000 và8102/1000 sai amount |

Tương tự, B DELTA phải từ chối mode đã được ghi false, còn G DELTA giữ lại vì null. Không tự thay bằng full, tự thêm metadata hay thực hiện kiểm tra nguồn thật để vượt nhánh ngoại lệ.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Dùng ma trận cấp sản phẩm thay cho cấp đối tượng

Nhóm ghi “nguồn SAP, đích BW/4HANA, ODP: có”. Dòng này mới là định hướng, chưa phải kiểm tra. Muốn ra quyết định phải bổ sung tuple và các điều kiện liên quan tới đối tượng, mode, revision, scope. Nếu chưa có bằng chứng, để `HOLD_EVIDENCE` với lý do cụ thể.

Sai lầm ngược lại là thấy một đối tượng không đạt rồi ghi “ODP không hỗ trợ nghiệp vụ này”. Một ca từ chối chỉ có giá trị ở phạm vi đã chứng minh. Không tổng quát hóa một hạn chế của revision hay landscape thành hạn chế toàn sản phẩm.

### Lỗi 2. Cho rằng metadata replication là tải đủ dữ liệu

Một đối tượng xuất hiện trong hồ sơ metadata có thể giúp xác định cấu trúc; chưa có nghĩa baseline đã đầy đủ hoặc thay đổi sau đó đã đến đích. Trong bài, cổng `decide` không nhận một dòng tiền nào; chỉ hàm `replaceFull` và `applyDelta` tạo trạng thái dữ liệu giả. Hai nhóm kiểm tra được tách để tránh sự đánh đồng. Cách sửa là ghi metadata và kết quả đối chiếu thành hai bằng chứng riêng; nếu chỉ có metadata, không xác nhận baseline hoặc delta đã đầy đủ.

### Lỗi 3. Biến full-only thành delta bằng bộ lọc tùy ý

Lọc theo một trường thời gian có thể là một chiến lược chọn dữ liệu cần thiết kế và kiểm chứng riêng; nó không tự tạo được bằng chứng về xóa, cập nhật đến muộn hay thay đổi không làm đổi trường đó. Với B DELTA, dữ kiện của bài là false. Không sửa nhãn kết quả thành true chỉ vì người học có thể lọc một mảng JavaScript.

### Lỗi 4. Coi một eventId mới là một dòng mới

Nếu UPSERT luôn được append, 8101/1000 và 8102/1000 sẽ tồn tại nhiều phiên bản trong một tập được gọi là “trạng thái hiện tại”. Nếu mục tiêu thật là lịch sử thì có thể cần nhiều phiên bản, nhưng phải có hợp đồng lịch sử riêng. Không đặt hai mục tiêu vào một tập rồi lựa phép SUM sau cùng để chữa. Với mục tiêu trạng thái hiện tại của fixture, sửa bằng cách thay ảnh sau ở đúng khóa; chỉ thêm phiên bản khi đã có hợp đồng lịch sử riêng.

### Lỗi 5. Xóa dòng âm như thể trừ thêm số tiền âm

Dòng 8103 có -100 ở baseline. Xóa nghĩa là nó không còn thuộc tập hiện tại; tổng tăng từ việc bỏ -100. Nếu biến thông điệp xóa thành một dòng -100 mới rồi cộng, tổng sẽ đi sai chiều. Không suy ra dấu của tác động từ tên thao tác; tính tác động theo trạng thái trước và sau.

### Lỗi 6. Dùng snapshot bộ phận để xóa toàn scope

Giả sử chỉ nhận các dòng company 1000 nhưng manifest vẫn khai hoàn chỉnh cho 1000 và 2000. Thuật toán không thể tự biết một thẻ manifest nói sai. Vì thế kiểm tra logic cần đi cùng tính đáng tin của bằng chứng snapshot. Trong fixture, thẻ hoàn chỉnh là tiên đề đã được cung cấp, không phải điều chương trình có thể chứng minh từ chính dữ liệu. Cách sửa là giữ lại quyết định thay thế toàn scope cho tới khi có bằng chứng hoàn chỉnh đúng phạm vi; không chỉ sửa complete thành true để vượt kiểm tra.

### Lỗi 7. Thử truy cập thật để lấp hồ sơ thiếu

Khi thấy thiếu quyền hoặc metadata, không dùng bài này để thử một endpoint hoặc đoán tài khoản. Đầu ra phù hợp là danh sách bằng chứng cần người chịu trách nhiệm cung cấp trong quy trình được phép. Quyền đọc tài liệu công khai không đồng nghĩa quyền đọc dữ liệu doanh nghiệp. Hệ quả của việc tự thử là vượt phạm vi được giao mà vẫn không tạo bằng chứng được chấp nhận; cách sửa là ghi HOLD phù hợp và chỉ dùng dữ liệu tổng hợp đã cấp.

## 12. Tình huống quyết định có điều kiện

### 12.1. Nâng revision mà không thay tên

D mang object name giống A nhưng revision rev4. Bằng chứng chỉ xác nhận rev3. Câu trả lời tốt là giữ `HOLD_EVIDENCE` và ghi “cần hồ sơ khớp rev4 cho mode DELTA, bao gồm hợp đồng khóa và ảnh thay đổi”. Không ghi “rev4 chắc vẫn được” và không kết luận “rev4 không hỗ trợ delta”.

Nếu bài tập sau cung cấp một thẻ mới đúng tuple và đủ điều kiện, có thể đánh giá lại. Dấu vết cũ vẫn cần giữ trong giải thích để biết vì sao quyết định đổi, không sửa ngược lịch sử thành “luôn đạt”.

### 12.2. Nâng release nguồn nhưng giữ bản đích

F đổi sourceRelease thành SRC_R8 nhưng bằng chứng SYN-F vẫn ghi SRC_R7. Bài không có thông tin cho phép suy luận tương thích tiến/lùi. Giữ lại để bổ sung bằng chứng là kết luận duy nhất có căn cứ. Đích không đổi không loại được rủi ro phía nguồn.

### 12.3. Khác client dù cùng đối tượng

E có metadata khớp nhưng thiếu chấp thuận cho client 200. Cổng quyết định dừng ở quyền. Không dùng thành công của A ở client 100 để thay cho phê duyệt E. Trong môi trường thật, còn cần giới hạn audience của dữ liệu; một người được xem kết quả tổng hợp chưa hẳn được xem chi tiết chứng từ.

### 12.4. Có full, chưa biết delta

G FULL có thể được chấp nhận theo thẻ giả; G DELTA phải giữ lại. Đề xuất hợp lý trong phạm vi bài là mô tả hai trạng thái riêng. Nếu nghiệp vụ chỉ chấp nhận delta thì yêu cầu chưa được đáp ứng. Không tự chọn tải full thật như một phương án thay thế, vì bài không có quyền và không có đánh giá tải nguồn.

### 12.5. Không có event mới trong một khoảng

Một mảng rỗng chỉ có nghĩa thuật toán nhận mảng rỗng. Trong fixture, nếu lastSeq vẫn là 100 nhưng người học yêu cầu endSeq106, hàm trả `END_WATERMARK`. Nó không coi 0 dòng là bằng chứng đủ tới 106. Muốn tuyên bố không có thay đổi cần một hợp đồng xác nhận boundary đáng tin cậy, không chỉ đếm dòng.

## Bài thực hành

Làm từng bài độc lập. Không sửa dữ kiện gốc để làm đáp án khớp. Với các bài dùng mã, chỉ thay đổi hằng số trong bản sao offline mà người học đang xem; không thao tác với nguồn SAP. Phần Đáp án gợi ý bài thực hành tách khỏi đề để có thể làm trước khi đọc đáp án.

### Bài 1. Chốt danh tính kiểm tra

Một đồng nghiệp đưa ghi chú: “Finance S4, invoice, delta supported”. Hãy liệt kê ít nhất tám yếu tố còn thiếu cần có trong hồ sơ và giải thích một ví dụ dùng nhầm bằng chứng nếu thiếu client hoặc revision. Không yêu cầu hostname, mật khẩu hoặc thử kết nối.

Đầu ra: một bản hồ sơ trống có tên trường, và một đoạn quyết định chưa đủ bằng chứng không quá năm câu.

### Bài 2. Phân biệt false với unknown

Dùng đúng bảng ứng viên để kết luận B DELTA, G DELTA và G FULL. Viết lý do và việc tiếp theo trên hồ sơ. Sau đó cho biết nếu biến `null` thành `false` vì “chưa thấy tài liệu” thì thông tin gì bị mất.

Đầu ra: ba quyết định và ba lý do, không có kết luận tổng quát rằng một công nghệ không hỗ trợ delta.

### Bài 3. Tính dòng và tiền sau từng sự kiện

Bắt đầu từ baseline, tính row count và tổng theo currency sau EV102, EV103 và EV106, chưa tính replay. Giải thích vì sao xóa 8103 làm VND tăng. Cho biết khóa đầy đủ nào phân biệt hai chứng từ 8101.

Đầu ra: bảng ba mốc, mỗi mốc có số dòng, VND, USD. Phải giải thích được dấu, không chỉ ghi đáp án.

### Bài 4. Tạo lỗi tổng khớp nhưng dữ liệu sai

Từ snapshot cuối, giảm amount 8101/1000 đi 10 và tăng amount 8102/1000 thêm 10. Tính lại row count và tổng. Chỉ ra phép kiểm tra nào trong mã phát hiện sai lệch và vì sao `COUNT + SUM theo currency` vẫn chưa đủ.

Đầu ra: các chỉ số vẫn khớp, danh sách hai khóa sai và kết luận nghiệm thu.

### Bài 5. Bảo vệ ranh giới full/delta

Xét ba biến thể: bỏ EV103 khỏi batch; giao lại EV102 với amount999; gán `complete=false` cho snapshot cuối. Dự đoán mã lỗi của từng biến thể trước khi đọc mã. Hãy nói baseline đầu vào có được phép biến thành kết quả nửa batch không.

Đầu ra: ba mã lỗi, một giải thích về nguyên tử và một giới hạn không được suy diễn sang runtime SAP.

### Bài 6. Viết biên bản bàn giao ngắn

Viết biên bản tối đa 12 dòng cho ứng viên A. Phải có tuple hoặc tham chiếu tới tuple bất biến, nguồn bằng chứng tổng hợp, mode, scope, baseline/watermark, số lần giao và event duy nhất, row count cuối, tổng theo đơn vị, đối chiếu toàn dòng, điều chưa xác nhận và người chịu trách nhiệm giả lập.

Đầu ra không được có tuyên bố đã kết nối, đã tải SAP, đã đo hiệu năng hoặc đã kiểm thử phân quyền thật. Sau đó thêm một dòng riêng nêu D đang chờ loại bằng chứng nào.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý và đáp án để tự kiểm tra</summary>

### Đáp án 1

Có thể chọn source alias, client, source product/release, target product/release, context, exact object ID, revision, mode, purpose, scope, loại ảnh thay đổi, xử lý xóa, evidence, quyền và mốc đối chiếu. Không cần thu thập bí mật kết nối.

Ví dụ dùng nhầm: lấy thẻ của client100 để xác nhận client200 sẽ bỏ qua phạm vi quyền khác nhau; lấy thẻ rev3 cho rev4 sẽ bỏ qua khả năng khóa hoặc ảnh thay đổi đã đổi. Giữ từng trường trong hồ sơ giúp người rà soát nhận ra hai hồ sơ không còn là cùng tổ hợp.

Ví dụ quyết định: “Chưa đủ bằng chứng cho yêu cầu DELTA. Ghi chú chưa xác định đúng tuple, mode eligibility và quyền theo scope. Chưa xác nhận hợp đồng thay đổi hoặc mốc đối chiếu. Giữ HOLD_EVIDENCE trên hồ sơ; yêu cầu người chịu trách nhiệm bổ sung artifact phù hợp trong quy trình đã được phép.” Nếu thông tin thiếu chính là quyền, cần ghi riêng blocker quyền thay vì che trong một kết luận chung.

### Đáp án 2

B DELTA là `REJECT_MODE` vì false được ghi rõ trong hồ sơ đúng tuple. G DELTA là `HOLD_EVIDENCE` vì null; G FULL là `ELIGIBLE_OFFLINE` vì full true và các cổng khác đạt. False và unknown dẫn tới hai hướng xử lý khác nhau. Đổi unknown thành false làm mất thông tin “chưa chứng minh”, có thể tạo một hạn chế sản phẩm không có căn cứ.

Việc tiếp theo: với B, giữ từ chối DELTA và ghi yêu cầu cần điều chỉnh hoặc phương án cần đánh giá riêng; không tự đổi mode. Với G DELTA, ghi cụ thể thiếu bằng chứng delta đúng tuple để người phụ trách bổ sung theo quy trình được phép. Với G FULL, được tiếp tục bài tính full trên fixture đã cấp, nhưng không kế thừa kết luận ấy sang delta hoặc runtime SAP.

### Đáp án 3

| Mốc | Dòng | VND | USD |
|---|---:|---:|---:|
| Sau EV102 | 5 | 1730 | 200 |
| Sau EV103 | 4 | 1830 | 200 |
| Sau EV106 | 5 | 2120 | 230 |

Sau EV101 VND tăng 200 thành 1780; EV102 giảm 50 thành 1730. EV103 bỏ -100 nên còn 1830. EV104 thêm 300 thành 2130; EV105 đổi USD thành 230; EV106 giảm company2000 từ80 xuống70 nên VND còn2120. Hai dòng 8101 khác trường company trong bộ khóa sáu thành phần. Replay EV102 không đổi trạng thái cuối.

### Đáp án 4

Vẫn có 5 dòng, VND2120 và USD230. Khóa company1000/document8101 bị1190 thay vì1200; company1000/document8102 bị560 thay vì550. `signature` khác dù tổng khớp. Không nghiệm thu đối chiếu toàn dòng. Sai lệch bù trừ minh họa vì sao một tổng đúng không chứng minh mọi chứng từ đúng.

### Đáp án 5

Bỏ EV103 tạo `DELTA_GAP` khi gặp EV104. EV102 cùng ID nhưng amount999 tạo `EVENT_ID_CONFLICT`. Snapshot `complete=false` tạo `FULL_MANIFEST`. Hàm làm việc trên bản sao, nên lỗi không được thay baseline đầu vào bằng trạng thái nửa batch. Đây chỉ là thuộc tính của hàm thuần bộ nhớ, không phải bảo đảm transaction hoặc thông báo lỗi từ SAP.

### Đáp án 6

Một biên bản đáp ứng yêu cầu có thể viết như sau:

```text
Case: A / SYN-A / EPOCH_1; owner giả lập: Finance Data Steward.
Tuple: LAB_S4_A,100,SRC_R7,TGT_R3,ABAP_CDS,LAB_I_INVOICE,rev3.
Purpose: PERSIST_CURRENT_STATE; quyết định DELTA: ELIGIBLE_OFFLINE.
Scope: client100, năm2026, company1000 và2000.
Contract: ảnh sau UPSERT, DELETE bằng khóa, dedup theo eventId+payload.
Baseline100: 5 dòng; VND1580, USD200.
Batch tới106: 7 lần giao, 6 event mới, 1 replay không đổi trạng thái.
Final106: 5 dòng; VND2120, USD230; không quy đổi hoặc cộng lẫn tiền tệ.
Toàn dòng khớp snapshot106 độc lập; các ca phá hợp đồng bị từ chối.
Chưa xác nhận runtime, quyền SAP thực tế, kết nối, tải hoặc hiệu năng.
Quyết định chỉ áp dụng dữ liệu tổng hợp trong bài, không chuyển sang client200.
D: HOLD_EVIDENCE; chờ hồ sơ đúng revision rev4 và mode DELTA.
```

Không dùng biên bản này làm giấy chấp thuận vận hành. Đó là cách trình bày một kết quả bài tập sao cho người khác có thể kiểm tra lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên sản phẩm “SAP S/4HANA” chưa xác định được loại source system, context và đối tượng cần đánh giá?
2. Một query đang đọc được CDS chứng minh điều gì, và vì sao chưa đủ để kết luận CDS đó hỗ trợ extraction delta?
3. Trong hợp đồng fixture, điều kiện nào cho phép dùng việc một khóa vắng khỏi full snapshot để xác định nó không còn trong trạng thái hiện tại?
4. Hai sự kiện khác eventId cùng cập nhật một business key có nhất thiết là giao lại không? Cần phân biệt hai danh tính nào?
5. Vì sao chạy chương trình vào ngày mới không thay thế được watermark106, và mảng rỗng không tự chứng minh đã đủ tới mốc ấy?
6. Các sequence101–106 liên tục và `authorized=true` có thể được dùng để suy ra thuộc tính ODQ hay quyền SAP thực tế không? Vì sao?
7. Khi company3000 được thêm vào scope nhưng tên đối tượng giữ nguyên, phần kết luận “snapshot hoàn chỉnh” cũ còn áp dụng thế nào?

## Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 1–7 sau khi tự trả lời</summary>

1. Tên sản phẩm chỉ nhận diện họ nguồn, không nêu đường cung cấp, provider, release hay revision. Cần tuple đầy đủ và mode để gắn bằng chứng với đúng kịch bản, thay vì lấy khả năng của cả sản phẩm thay cho đối tượng.
2. Nó chỉ là bằng chứng cho kịch bản query đã nêu. Extraction có điều kiện riêng về đối tượng, phiên bản và annotation; delta lại cần cơ chế và hợp đồng thay đổi riêng, nên không thể suy từ “đọc được” sang “trích xuất delta đầy đủ”.
3. Snapshot phải hoàn chỉnh cho đúng scope tại watermark đã chốt, và mục tiêu cho phép thay thế trạng thái hiện tại. Một file có bộ lọc hẹp hoặc manifest chưa đáng tin không đủ căn cứ xóa các khóa vắng mặt trên toàn scope.
4. Không. Business key nhận diện dòng nghiệp vụ, eventId nhận diện lần thay đổi; một lần thay đổi mới có thể hợp lệ cho cùng dòng. Trong fixture chỉ cùng eventId và toàn payload giống nhau mới là replay được bỏ qua.
5. Ngày thực thi là thời gian người học chạy mã, còn watermark là boundary logic của dữ liệu. Mảng rỗng không cung cấp bằng chứng đã nhận đủ; nếu lastSeq100 nhưng yêu cầu106, fixture báo `END_WATERMARK` thay vì chứng nhận không có thay đổi.
6. Không. Cả hai là tiên đề tổng hợp phục vụ kiểm tra tất định; số tăng liên tục không phải cam kết của ODQ và một boolean trong bộ nhớ không phải kết quả kiểm thử phân quyền. Kết luận chỉ giới hạn trong fixture đã cấp.
7. Kết luận cũ chỉ có giá trị cho company1000 và2000 theo scope cũ. Thêm company3000 đòi bằng chứng và boundary của phạm vi mới; không thể sửa nhãn “hoàn chỉnh” trong manifest cũ để làm dữ liệu thiếu trở thành đủ.

</details>

## 13. Từ kết quả học tập đến câu hỏi dự án

Khi bàn giao một hồ sơ ngoài bài học, hãy tách câu hỏi hỗ trợ sản phẩm, câu hỏi dữ liệu và câu hỏi vận hành. Một người có thể chịu trách nhiệm nhiều phần, nhưng từng kết luận cần loại bằng chứng phù hợp.

| Người nhận theo vai trò | Câu hỏi cần làm rõ trong quy trình đã được phê duyệt | Đầu ra cần có |
|---|---|---|
| Chủ ứng dụng nguồn | Đúng đối tượng/revision nào phản ánh nghiệp vụ và scope yêu cầu? | Hồ sơ định danh và ý nghĩa nghiệp vụ đã xác nhận |
| Người phụ trách nền tảng SAP | Tài liệu/giới hạn nào áp dụng cho tổ hợp nguồn–đích và mode? | Tham chiếu chính thức đúng phiên bản, điều kiện còn thiếu |
| Chủ dữ liệu | Đơn vị, dấu, khóa, xóa và lưu trữ được hiểu như thế nào? | Hợp đồng dữ liệu và bộ đối chiếu được chấp nhận |
| Người phụ trách quyền | Phạm vi và người xem nào được phép sử dụng? | Bằng chứng chấp thuận phù hợp, không phải bí mật tài khoản |
| Người phụ trách BW | Hợp đồng ảnh thay đổi có phù hợp thiết kế đích dự kiến không? | Đánh giá thiết kế, không thay thế một lần kiểm tra vận hành |

Bảng là danh sách câu hỏi để chuẩn bị, không phải chỉ thị liên hệ người thật hoặc yêu cầu họ mở quyền. Không tự gửi thông điệp, truy cập dữ liệu hoặc thay đổi hệ thống dựa vào bài học này. Nếu một câu hỏi chưa có đáp án, ghi blocker với phạm vi và người chịu trách nhiệm trong hồ sơ được phép.

### 13.1. Khi nào phải đánh giá lại?

Các dấu hiệu nên mở lại quyết định gồm: đổi nguồn logic hoặc client, nâng release có liên quan, thay revision đối tượng, đổi mode, đổi khóa hay scope, thay hợp đồng xóa/ảnh thay đổi, thay audience hoặc mục đích sử dụng. Không chỉ nâng cấp phần mềm mới làm quyết định cũ hết phù hợp.

Ví dụ, thêm company3000 vào báo cáo làm scope thay đổi ngay cả khi mã đối tượng không đổi. Snapshot đầy đủ cho 1000 và2000 không còn là snapshot đầy đủ cho scope mới. Hãy tạo quyết định cho phạm vi mới và bằng chứng tương ứng, không chỉ sửa bộ lọc trong mô tả cuối.

### 13.2. Điều kiện nghiệm thu riêng cho bài này

Một bài làm đạt phải phân biệt tài liệu chính thức với giả định fixture; nêu đúng các quyết định A–G; tính đúng baseline và snapshot cuối; xử lý được replay, xóa dòng âm và khóa company; phát hiện sai bù trừ; từ chối dữ liệu phá hợp đồng; không tuyên bố đã kiểm chứng SAP runtime.

Một bài làm chưa đạt nếu chỉ đưa tổng tiền đúng nhưng không chứng minh khóa; nếu đổi B thành delta vì muốn tải nhanh; nếu dùng bằng chứng rev3 cho rev4; hoặc nếu coi `authorized=true` trong mã là bằng chứng quyền ở hệ thống thật. Những sai lầm này là sai phạm vi kết luận, không chỉ sai cú pháp.

## Checklist nghiệm thu

- [ ] Ghi đủ source alias, client, release nguồn/đích, context, object và revision; không dùng tên hiển thị thay tuple.
- [ ] Ghi purpose, mode và scope riêng; không lấy kết quả truy cập ảo hoặc FULL làm bằng chứng DELTA.
- [ ] Tách nguồn SAP chính thức khỏi thẻ SYN tổng hợp; chỉ rõ tài liệu nào xác nhận cơ chế, không giả nhận hỗ trợ landscape thật.
- [ ] Đánh giá riêng quyền sử dụng và bằng chứng kỹ thuật; E dừng ở `HOLD_AUTHORIZATION` dù metadata khớp.
- [ ] Bảo toàn ba trạng thái true/false/null; B DELTA là từ chối mode, G DELTA là thiếu bằng chứng.
- [ ] Giữ D/F chờ đúng revision/release, C bị từ chối theo thẻ giả; không tổng quát thành hạn chế sản phẩm.
- [ ] Dựng baseline100 đủ 5 khóa trong đúng scope; kiểm tra VND1580 và USD200 riêng theo đơn vị mô phỏng.
- [ ] Xử lý đúng ảnh sau và xóa dòng âm; không append snapshot hoặc cộng ảnh sau như số tăng thêm.
- [ ] Nhận diện đúng 7 lần giao, 6 event duy nhất, 1 replay; payload khác cùng eventId phải bị từ chối.
- [ ] Các ca gap, sai thứ tự, thiếu boundary, sai client, duplicate full key và manifest incomplete đều không được coi là đạt.
- [ ] So toàn khóa/currency/amount với snapshot106 độc lập: 5 khóa, VND2120, USD230; ca sai bù trừ phải bị phát hiện.
- [ ] Biên bản nêu owner giả lập, phạm vi quyết định và runtime chưa xác nhận; không chứa bí mật, endpoint hoặc tuyên bố đã kết nối/tải SAP.

## 14. Kết luận

Kiểm tra source system không phải là tìm một dấu tích “SAP supported”. Đó là nối đúng danh tính nguồn–đích–đối tượng với tài liệu phù hợp, bằng chứng đúng revision, quyền đúng scope và hợp đồng dữ liệu có thể đối chiếu. Full, delta và truy cập ảo là những yêu cầu cần đánh giá riêng.

Trong fixture này, chỉ kết luận đủ điều kiện offline theo từng hồ sơ đã cho; với A, kết quả delta khớp snapshot106 ở 5 khóa, VND2120 và USD230. Giá trị của bài nằm ở khả năng giải thích vì sao kết quả ấy đúng, vì sao các ca còn thiếu bị giữ lại và vì sao không thể dùng một phép tính trong bộ nhớ để tuyên bố đã xác nhận runtime SAP.

## Tài liệu tham khảo

Chỉ các tài liệu SAP công khai sau được dùng làm cơ sở sản phẩm trong bài. Liên kết khóa học có thể được SAP cập nhật; khi dùng vào dự án, đọc lại phần điều kiện và đối chiếu với tài liệu đúng phiên bản của landscape. Không có SAP Note yêu cầu đăng nhập nào được giả vờ là đã đọc trong bài này.

1. [Comparing Data Provisioning Options in SAP BW/4HANA](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/comparing-data-provisioning-options-in-sap-bw-4hana) — phân biệt kiểu cung cấp dữ liệu.
2. [Identifying SAP BW/4HANA Source Systems and Their Use Cases](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-sap-bw-4hana-source-systems-and-their-use-cases) — các nhóm source system.
3. [Using ODP_SAP DataSources](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/using-odp-sap-datasources) — nhánh extractor và điều kiện provider.
4. [Loading Data Using ABAP CDS Views](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views) — extraction CDS và các cơ chế delta cần phân biệt.
5. [Identifying Delta Process Properties](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/identifying-delta-process-properties) — ngữ nghĩa ảnh thay đổi và thứ tự.
6. [Using ABAP CDS Views Related to SAP BW/4HANA Context](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/using-abap-cds-views-related-to-sap-bw-4hana-context) — phân biệt các kịch bản tiêu thụ CDS.
