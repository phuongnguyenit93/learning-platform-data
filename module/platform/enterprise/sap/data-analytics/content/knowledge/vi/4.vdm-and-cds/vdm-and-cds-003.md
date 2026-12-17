# Kiểm tra trạng thái phát hành và phạm vi sử dụng của CDS

> Một CDS tồn tại trong hệ thống, xuất hiện trong công cụ tìm kiếm hoặc trả về đúng một số tổng chưa đủ để chọn làm nền cho sản phẩm dữ liệu. Phải chứng minh đối tượng được phát hành cho **đúng cách sử dụng**, ở **đúng hệ thống và phiên bản**, rồi kiểm tra các trường thực sự cần dùng, vòng đời và kết quả nghiệp vụ trên đường tiêu thụ dự kiến.

## Mục tiêu học tập

- Phân biệt sự tồn tại kỹ thuật, trạng thái phát hành, hợp đồng ổn định, phạm vi tái sử dụng và khả năng nghiệp vụ của một CDS.
- Lập hồ sơ kiểm tra theo edition/release, đối tượng, trường, kiểu sử dụng, công cụ và bằng chứng có thời điểm.
- Giải thích vì sao `Released` cho key user, `Released` cho cloud development, C2 remote API và extraction không thay thế cho nhau.
- Đưa ra quyết định riêng cho phát triển mới, nội dung đang chạy và kế hoạch chuyển sang successor khi có deprecation.
- Thiết kế phép đối chiếu giữ grain, tập khóa, số tiền theo công ty và quyền khi thay nguồn CDS.

## 1. Câu hỏi cần chốt là “được dùng để làm gì?”

Một nhóm muốn lấy dữ liệu chứng từ SAP cho bốn đầu ra: báo cáo phân tích nhúng, một custom CDS, sản phẩm dữ liệu trong kho và một ứng dụng gọi API từ xa. Nếu nhóm chỉ tìm tên view chứa chữ “sales” và chụp ô `Released`, hồ sơ vẫn chưa trả lời được đầu ra nào được hỗ trợ.

Tách ít nhất sáu câu hỏi:

| Câu hỏi | Điều phải ghi nhận | Không được suy ra từ đó |
|---|---|---|
| Đối tượng có trong hệ thống đích không? | Tên kỹ thuật, loại đối tượng, hệ/client nếu liên quan | Tự động được SAP phát hành cho mọi hình thức tái sử dụng |
| Phát hành theo hợp đồng nào? | C0, C1, C2 hoặc cơ chế có ý nghĩa với đối tượng đang kiểm | Mọi hợp đồng tương đương nhau |
| C1 có phạm vi hiển thị nào? | Key user tools, cloud development, hoặc cả hai | Key user được phép thì developer cũng được phép |
| Có phù hợp kịch bản không? | Supported capabilities, modeling pattern, tài liệu riêng | Tên hoặc tiền tố đã bảo đảm analytical query/extractor |
| Có đủ ngữ nghĩa không? | Trường, khóa, đơn vị, dấu, kỳ, trạng thái và grain | Release state bảo đảm công thức doanh thu của dự án |
| Có vận hành qua đường dự kiến không? | Quyền, kết nối, dịch vụ, giới hạn và bằng chứng thử | Data preview thành công là nghiệm thu toàn luồng |

**Đầu ra của bài** là phiếu quyết định sử dụng, không phải một danh sách view “đẹp”. Phiếu phải có kết luận cho đúng một đường tiêu thụ và nêu rõ phần chưa kiểm chứng. Một CDS có thể phù hợp cho một custom model nhưng chưa đủ bằng chứng để đưa vào luồng delta; hai kết luận đó không mâu thuẫn.

Khi làm bài tập hoặc khảo sát thật, dùng trạng thái `Đã xác minh`, `Không phù hợp` và `Chưa đủ bằng chứng`. Không đổi `Chưa đủ bằng chứng` thành `Không hỗ trợ`, cũng không đổi nó thành `Đạt` vì cần chốt tiến độ.

## 2. Tách bốn lớp thông tin thường bị gom thành một chữ “Released”

### 2.1. Trạng thái phát hành và hợp đồng ổn định

Trong ADT, SAP mô tả release state ở tab **API State** của **Properties** đối với loại đối tượng hỗ trợ phát hành API. Đối tượng `Released` có thể dùng theo mục đích của hợp đồng tương ứng; `Deprecated` cần được thay bằng đối tượng kế nhiệm phù hợp; `Decommissioned` không còn nhằm cho sử dụng sản xuất và không còn được hỗ trợ. Đây là thuộc tính của đối tượng và mục đích dùng, không phải chứng nhận số liệu của báo cáo. [SAP — Released APIs](https://help.sap.com/docs/abap-cloud/abap-development-tools-user-guide/released-apis?locale=en-us).

Cần đọc đúng lớp thông tin: tài liệu ADT hiện nêu `Decommissioned` **ở cấp development object** đang giới hạn cho remote API C2. Không vì vậy mà bỏ qua vòng đời CDS view/phần tử ở mục 4; cũng không suy rằng mọi object C1 sẽ có cùng trạng thái hoặc cột hiển thị trong ADT.

Các hợp đồng CDS không phải ba mức chất lượng xếp tăng dần:

| Hợp đồng | Câu hỏi định hướng | Cách tránh dùng sai |
|---|---|---|
| C0, extension | Có điểm mở rộng được phép cho kiểu mở rộng dự kiến không? | Không coi quyền mở rộng cấu trúc là quyền đọc/tái sử dụng toàn bộ view |
| C1, system-internal use | Có thể dựa vào đối tượng để xây nội dung trong hệ thống theo phạm vi được phát hành không? | Kiểm tiếp key user/cloud development và capability |
| C2, remote API use | Đường API bên ngoài và giao diện công khai nào nằm trong hợp đồng? | Không lấy C2 đơn lẻ làm bằng chứng đối tượng nền được dùng làm nguồn custom CDS nội bộ |

Tổng quan ba hợp đồng nằm trong tài liệu [SAP — Stability Contracts for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/2e4edbede2f94fb7b7f6eac856c02b19.html?locale=en-US&state=PRODUCTION&version=2025.002). Nguồn này thuộc nhánh S/4HANA on-premise; trước khi áp dụng tên trường hoặc thao tác cụ thể phải chọn nhánh tài liệu khớp hệ đích.

### 2.2. Hai phạm vi C1 phải đọc riêng

C1 có thể phát hành cho **Use in Key User Tools**, **Use in Cloud Development**, hoặc cả hai. Vì vậy, ảnh chụp một cột `Released` mà không có tên cột là bằng chứng thiếu. Một đội dùng Custom CDS Views và đội dùng ABAP Cloud trong ADT có thể nhận hai kết luận khác nhau cho cùng một đối tượng. Tài liệu C1 cũng lưu ý trạng thái `Released` trên trang mô tả CDS riêng thường nói đến key user tools. [SAP — Stability Contract for System-Internal Use (C1)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/b6fe6846e9c7488e8c7e6d4289918fe3.html).

Với SAP S/4HANA Cloud Public Edition, nguồn C1 này còn nêu developer extensibility chỉ có trong **3-system landscape**. Do đó, release của view không thay bằng chứng rằng landscape và công cụ phát triển dự kiến đã đáp ứng điều kiện; không áp điều kiện riêng này thành quy tắc chung cho mọi edition.

Bảng sau là **tình huống giả lập**, không phải danh sách CDS thật:

| Đối tượng giả lập | Key user | Cloud development | Nhiệm vụ | Kết luận ở cổng release |
|---|---|---|---|---|
| K-01 | Released | Not Released | Custom model bằng key user | Có thể qua cổng này cho key user; còn các cổng khác |
| K-01 | Released | Not Released | Custom code ABAP Cloud | Chưa đủ điều kiện dùng theo C1 cloud development |
| K-02 | Released | Released | Custom code ABAP Cloud | Có thể qua cổng release cho đường đã nêu |
| K-03 | Chưa xác minh | Chưa xác minh | Cần giao tiếp từ hệ ngoài | Xác minh đúng remote API, không chọn từ ảnh C1 |

Không “sửa cho thành Released” một đối tượng SAP-delivered để hợp thức hóa lựa chọn. Nếu không đáp ứng đường dùng, ghi nhận khoảng thiếu và tìm nguồn/đường tiêu thụ được hỗ trợ. Trạng thái `Published` của custom content do đội xây cũng không biến CDS SAP nền thành một API được SAP phát hành cho phạm vi khác.

### 2.3. Capability và modeling pattern không phải release state

SAP dùng `ObjectModel.supportedCapabilities` để mô tả các kịch bản sử dụng phù hợp; một view có thể có nhiều capability. `ObjectModel.modelingPattern` thể hiện ý định mô hình hóa chính. Chúng giúp chọn đúng nguồn cho SQL, mô hình CDS, association, phân tích hoặc extraction; không nên xem capability là danh sách quyền người dùng. [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2025.002).

Áp dụng vào khảo sát: tạo hai hàng bằng chứng riêng, một cho **release/visibility**, một cho **kịch bản phù hợp**. Không kết luận “không thể chạy” chỉ từ capability không trùng, cũng không bỏ qua sự lệch kịch bản vì một thử nghiệm nhỏ chạy được. Cần làm rõ tính hỗ trợ, hiệu quả và lựa chọn thay thế trước khi cam kết vận hành.

### 2.4. C2 không phải đường tắt đến extraction hoặc tái sử dụng nội bộ

Trong mô tả C2, truy cập từ xa được thực hiện qua dịch vụ bên ngoài, ví dụ OData; hợp đồng bảo vệ giao diện của đường API đó. C2 không phải giấy phép chung để dựa trực tiếp vào mọi view nền. [SAP — Stability Contract for Remote API Use (C2)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/f5d11edc58194da4b87febfe6fa84a43.html?locale=en-US).

Khi cần sản phẩm dữ liệu trong Datasphere/BW, phiếu kiểm tra phải ghi rõ cơ chế: truy vấn trực tiếp, sao chép, API hay extractor cụ thể. “Hệ ngoài đọc được dữ liệu” không chứng minh có delta, cơ chế xóa, thứ tự thay đổi hoặc khả năng khôi phục khi lỗi. Nếu view đồng thời có những bằng chứng khác, đánh giá riêng từng bằng chứng, không suy từ chữ C2.

## 3. Đóng đinh hệ thống, phiên bản và danh tính đối tượng

### 3.1. Không dùng tài liệu “Latest” thay bằng chứng hệ đích

Một link mở ra phiên bản mới nhất giúp tìm hiểu khái niệm, nhưng chưa cho biết hệ đang chạy có đối tượng đó hay trạng thái đó. Phiếu kiểm tra nên có:

- Sản phẩm và edition; release, FPS/SPS hoặc mốc cập nhật có liên quan.
- Hệ thống/client và môi trường khảo sát; không trộn bằng chứng DEV với quyết định PRD.
- Tên kỹ thuật CDS/entity, loại đối tượng và tên mô tả để người khác tìm lại.
- Công cụ/đường tiêu thụ dự kiến và loại phát triển: key user, developer hay remote service.
- Thời điểm kiểm, tài khoản/role đại diện và nguồn bằng chứng.
- Tên trường/cột release state, contract và visibility đã đọc, không chỉ giá trị rời.

Ví dụ sai: “View X đã Released, xem link SAP”. Ví dụ có thể nghiệm thu: “Ở hệ khảo sát QAS-P, nhánh sản phẩm và release được SYS-01 xác nhận, đối tượng X có C1 cloud-development Released theo E-03; nội dung mới dùng đúng đường đó, các trường F1/F2 chưa bị đánh dấu deprecated; extraction chưa nằm trong quyết định.”

Thông tin hệ thống trong ví dụ phải đến từ bằng chứng của chính hệ đích khi triển khai. Không tự điền edition, mốc phát hành, role hoặc ngày kiểm để biến mẫu thành biên bản đã chạy.

### 3.2. Đọc danh tính chính xác, không đoán từ tiền tố

Tên thân thiện có thể gần giống nhau giữa cube, query, interface và extraction source. Cùng tên trên trang tài liệu cũng không bảo đảm cùng thế hệ đối tượng ở hai release. Ghi chính xác tên kỹ thuật được công cụ và trang mô tả chỉ ra; giữ liên kết giữa tên đó với evidence ID.

Tài liệu [SAP — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html) mô tả các cột trạng thái riêng cho key user/cloud development, thông tin capability và chi tiết deprecation/successor. Tên cột hoặc biến thể có thể thay đổi theo phiên bản. Khi chụp bằng chứng, giữ cả tên đối tượng, tiêu đề cột và bối cảnh phiên bản; không cắt ảnh chỉ còn một dấu xanh.

Phiếu “không tìm thấy” cũng phải nêu phạm vi đã tìm. Đối tượng không hiện trong một app có thể do release, quyền, kiểu đối tượng, bộ lọc hoặc việc chọn nhầm công cụ. Trước khi kết luận SAP không cung cấp, kiểm lại đúng danh tính và điều kiện tìm kiếm trong phạm vi được cấp.

## 4. Kiểm đến trường, quan hệ và vòng đời thực sự đang dùng

### 4.1. Một view còn dùng được không bảo đảm mọi phần tử phù hợp cho nội dung mới

Lập danh sách **các phần tử cần dùng**, gồm khóa, amount/currency, ngày, trạng thái, trường phân quyền và association cần điều hướng. Với mỗi phần tử, ghi trạng thái/ghi chú kế nhiệm nếu có, ngữ nghĩa và bằng chứng kiểm. Nếu view được phát hành nhưng trường quyết định grain hoặc công thức đã deprecated, không bỏ qua vì các trường khác vẫn dùng được.

Mẫu kiểm giả lập:

| Thành phần cần dùng | Vai trò trong sản phẩm dữ liệu | Rủi ro phải kiểm |
|---|---|---|
| Khóa nguồn và dòng | Nhận lại không tạo bản ghi mới; truy chứng từ | Khóa successor đổi cấp chi tiết hoặc mất ngữ cảnh nguồn |
| Amount và currency | Số tiền có đơn vị, không cộng lẫn loại tiền | Trường thay thế dùng currency role khác |
| Posting date và fiscal period | Chọn phát sinh đúng kỳ | Trường thay thế là document date hoặc kỳ được suy khác |
| Company code | Đối soát và giới hạn quyền | Successor gom hoặc đổi cách xác định công ty |
| Association tới thông tin bổ sung | Làm giàu/điều hướng | Cardinality, điều kiện hiệu lực hoặc trường đích thay đổi |
| Trường phân loại đang bị deprecated | Phân nhóm nghiệp vụ | Cần mapping và xác nhận lại, không chỉ đổi tên cột |

### 4.2. Deprecated, planned decommissioning và successor

Tài liệu lifecycle của SAP phân biệt view/element `Released`, `Deprecated` và giai đoạn không còn sử dụng; view hoặc phần tử deprecated có thể có mốc planned decommissioning. Không phải mọi deprecation đều có một ngày ngừng ngay, cũng không nên xây nội dung mới trên nguồn deprecated chỉ vì nó vẫn trả số. Kiểm thông tin kế nhiệm và ngày được công bố trên đúng hệ/tài liệu. [SAP — Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US).

Quyết định cần tách:

| Tình huống | Cách xử lý trong hồ sơ dự án |
|---|---|
| Thiết kế mới, ứng viên deprecated | Ưu tiên tìm successor phù hợp; nếu chưa có giải pháp, ghi blocker/ngoại lệ cần người có thẩm quyền quyết định, không tự đổi trạng thái |
| Nội dung hiện hữu vẫn hoạt động | Kiểm ảnh hưởng, hướng dẫn lifecycle và thời hạn; lập kế hoạch chuyển có đối soát, không tắt mù |
| Có planned decommissioning | Ghi chính xác mốc công bố, hệ bị ảnh hưởng, người chịu trách nhiệm và bằng chứng thử trên phiên bản đích |
| Có successor nhưng ngữ nghĩa khác | Làm mapping và kiểm thử nghiệp vụ; không thay tên view hàng loạt rồi coi là xong |
| Chưa xác định được successor | Giữ trạng thái khoảng thiếu, xác minh qua nguồn hỗ trợ được phép, không bịa mã đối tượng thay thế |

Chính sách [SAP CDS View Deprecation Policy](https://help.sap.com/docs/business-accelerator-hub/sap-business-accelerator-hub/sap-cds-view-deprecation-policy?locale=en-US&version=Cloud) có phạm vi áp dụng và ngoại lệ riêng. Không lấy một quy tắc vòng đời từ đó để tự tính ngày ngừng cho mọi view trong mọi hệ. Trong hồ sơ chỉ ghi ngày SAP công bố cho đối tượng/phạm vi đã kiểm, cùng ngày dự án dự kiến chuyển; hai ngày không được nhập làm một.

### 4.3. Tách release khỏi extraction, delta và quyền

Nếu dự án cần trích xuất, kiểm tiếp đúng extraction source và chế độ được hỗ trợ. SAP có tài liệu cho `I_DataExtractionEnabledView` để tra view được bật extraction và phân biệt khả năng initial/CDC delta; thông tin này cần được đọc ở nhánh sản phẩm phù hợp. Nó không thay một lần thử đường nạp đích. [SAP — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html).

Tương tự, release state không cấp role đọc dữ liệu. Một admin preview được toàn công ty không chứng minh người dùng báo cáo hoặc technical user của luồng nạp có phạm vi phù hợp. Không lách quyền bằng cách chọn một lớp dữ liệu khác rồi gọi đó là “nguồn đã Released”.

## 5. Quy trình kiểm tra có cổng chặn

```mermaid
flowchart TD
    A["Chốt đầu ra và kiểu sử dụng"] --> B["Xác nhận edition release và hệ đích"]
    B --> C["Định danh đúng CDS và phần tử cần dùng"]
    C --> D["Đọc contract release state và visibility"]
    D --> E{"Đúng phạm vi sử dụng?"}
    E -->|"Không hoặc chưa biết"| F["Ghi khoảng thiếu và tìm phương án khác"]
    E -->|"Có bằng chứng"| G["Kiểm capability lifecycle và successor"]
    G --> H["Đối chiếu grain khóa tiền kỳ và quyền"]
    H --> I["Thử đúng đường tiêu thụ và các ngoại lệ"]
    I --> J{"Đủ bằng chứng chấp nhận?"}
    J -->|"Chưa"| F
    J -->|"Đủ"| K["Lưu quyết định có phạm vi và điều kiện kiểm lại"]
```

Một lượt thực hiện có thể chia thành các hành động sau:

1. Chủ sản phẩm mô tả người dùng nhận đầu ra gì, dùng trường nào và cần tái lập kỳ nào.
2. Nhóm kỹ thuật xác nhận hệ đích và danh tính CDS; tìm đúng trang mô tả và công cụ kiểm.
3. Ghi trạng thái/contract/visibility cùng nguồn bằng chứng. Thông tin mâu thuẫn thì dừng quyết định, không chọn nguồn thuận lợi hơn.
4. Đọc phần tử deprecated, kế nhiệm và capability liên quan tới đường dùng.
5. Xác định tập khóa, dấu tiền, tiền tệ, ngày/kỳ, phạm vi tổ chức và quyền tham chiếu.
6. Thử trên phạm vi được phép; kết quả kỳ vọng phải tính độc lập từ chứng từ mẫu, không lấy từ chính query đang kiểm.
7. Chỉ chấp nhận phần đã kiểm; giao rõ người xử lý khoảng thiếu và điều kiện mở rộng quyết định.

Kết quả `Đạt cho cloud-development reuse` không được tái sử dụng nguyên văn trong tài liệu `Đạt cho delta extraction`. Muốn thêm đường dùng phải bổ sung bằng chứng và quyết định mới.

## 6. Sản phẩm mẫu: chọn CDS mới và chuyển nội dung đang dùng

### 6.1. Bối cảnh và bằng chứng giả lập

Tất cả mã `MOCK_*`, trạng thái, evidence ID và dữ liệu trong case này là **mô phỏng học tập**, không phải tên CDS SAP thật, không xác nhận một tenant hay phiên bản thực tế đã có tính năng. Nhóm cần xây custom model theo đường cloud development và thay một báo cáo key user cũ. Phạm vi chỉ là phát sinh doanh thu posted theo posting date tháng 11, VND, hai công ty A/B, cùng ledger đã chốt; không bao gồm extraction trong lần phê duyệt này.

SYS-01 của bài giả định hệ QAS-C thuộc SAP S/4HANA Cloud Public Edition 2608, nằm trong 3-system landscape và đã xác nhận điều kiện developer extensibility cho đường dùng này. Đây là cấu hình của bộ mô phỏng, không phải khẳng định tenant thật đã được kiểm. Khi áp dụng thật phải thay bằng edition/release, landscape và điều kiện cụ thể có bằng chứng. Các bằng chứng giả lập E-01 đến E-04 được xem là ảnh chụp đồng thời, không trộn từ hai hệ:

| Ứng viên giả lập | Release/visibility theo bằng chứng | Phần tử và đường dùng | Kết luận sơ bộ |
|---|---|---|---|
| `MOCK_SALES_OLD` | C1 key user Deprecated; cloud development Not Released | Báo cáo key user hiện hữu; có successor theo E-01 | Không chọn cho custom development mới; đánh giá chuyển báo cáo cũ |
| `MOCK_SALES_NEW` | C1 Released cho cả key user và cloud development | E-02 xác nhận capability phù hợp mô hình; các trường cần dùng chưa deprecated | Qua cổng release cho hai đường nội bộ, còn phải thử ngữ nghĩa/quyền |
| `MOCK_REMOTE_SALES` | Chỉ có bằng chứng C2 cho remote service | E-03 mô tả endpoint, chưa có bằng chứng C1 tái sử dụng nội bộ | Không dùng E-03 để phê duyệt làm nguồn custom CDS |
| `MOCK_EXTRACT_SALES` | E-04 ghi extraction-enabled trên hệ bài tập | Chế độ delta và kết nối đích chưa kiểm | Chưa phê duyệt delta; không thuộc quyết định hiện tại |

Danh sách này minh họa cách đọc bằng chứng, không cho phép tạo hoặc tự sửa contract. Chủ nguồn chịu trách nhiệm xác nhận định danh thật, chủ chỉ tiêu xác nhận nghĩa của doanh thu và người quản lý quyền xác nhận phạm vi từng vai trò.

### 6.2. Bộ chứng từ kiểm soát và kết quả kỳ vọng

Mỗi dòng là một dòng doanh thu posted. Khóa thật phải được ghép đủ hệ/client, công ty, năm tài chính, số và dòng chứng từ theo đối tượng; mã L chỉ là nhãn của bộ mẫu. Số tiền kinh doanh được định nghĩa riêng là `revenue = − FI signed amount` cho nhóm tài khoản doanh thu đã chọn trong case.

| Nhãn | Công ty | Ngày hạch toán | FI signed, triệu VND | Revenue, triệu VND | Ý nghĩa |
|---|---|---|---:|---:|---|
| L1 | A | 05/11 | −100 | +100 | Hóa đơn |
| L2 | A | 10/11 | +20 | −20 | Credit memo |
| L3 | A | 20/11 | −40 | +40 | Hóa đơn độc lập |
| L4 | B | 07/11 | −80 | +80 | Hóa đơn |
| L5 | B | 15/11 | −30 | +30 | Chứng từ gốc bị đảo |
| L6 | B | 15/11 | +30 | −30 | Dòng đảo L5 |
| L7 | B | 18/11 | −50 | +50 | Chứng từ thay thế |
| **Tổng R1** | **A+B** | **Tháng 11** | **−250** | **250** | **7 khóa, không lược cặp net-zero** |

Tính độc lập:

```text
A: 100 − 20 + 40 = 120
B: 80 + 30 − 30 + 50 = 130
Toàn phạm vi: 120 + 130 = 250 triệu VND
FI signed: −120 và −130, tổng −250
```

Successor thử lần đầu trả năm khóa L1/L2/L3/L4/L7, doanh thu A=120/B=130/tổng 250. Nó **chưa đạt hợp đồng chi tiết bảy dòng**, dù mọi subtotal bằng. Thiếu L5/L6 làm mất bằng chứng đảo. Nếu successor được thiết kế hợp lệ theo grain khác, nhóm phải thay đổi hợp đồng đầu ra có phê duyệt và cung cấp đường truy vết tương đương; không mặc nhiên kết luận view sai hoặc gán thêm dòng giả cho khớp.

Một lỗi khác là đích A=140/B=110/tổng 250: số tổng không đổi nhưng công ty sai. Một lỗi join lặp L7 thêm lần nữa làm B=180 và tổng 300. Ba phép thử độc lập này bắt ba loại lỗi khác nhau: mất chi tiết net-zero, sai phân bổ và fanout.

### 6.3. Phiếu quyết định sử dụng hoàn chỉnh

Đây là hồ sơ mẫu đã điền cho **case giả lập**, không phải xác nhận triển khai:

```yaml
usage_decision:
  id: CDS-USE-01
  environment_evidence: SYS-01-QAS-C
  product_edition_in_training_case: SAP_S4HANA_Cloud_Public_Edition
  release_in_training_case: "2608"
  system_landscape_in_training_case: three_system
  candidate: MOCK_SALES_NEW
  requested_uses:
    - key_user_model_replacement
    - cloud_development_custom_model
  excluded_use: delta_extraction_to_external_warehouse
  release_evidence: E-02
  release_contract: C1
  visibility_required:
    key_user_tools: Released
    cloud_development: Released
  required_elements:
    - full_source_item_key
    - company_code
    - posting_date
    - fiscal_year_and_period
    - signed_amount_and_currency_role
    - accounting_status
  business_scope: posted_revenue_items_november_vnd_A_B
  grain: one_posted_revenue_item_per_full_source_key
  baseline: R1-seven-keys
  expected_business_amount:
    A: 120
    B: 130
    A_and_B: 250
  expected_fi_signed_total: -250
  expected_unit: million_VND
  decision: conditional_acceptance_after_T01_to_T08_pass
  business_confirmer: metric_owner_in_training_case
  technical_confirmer: cds_consumer_owner_in_training_case
  security_confirmer: access_owner_in_training_case
  recheck_trigger: target_release_or_required_element_or_consumption_path_change
```

`conditional_acceptance_after_T01_to_T08_pass` không có nghĩa các ca đã chạy thật. Biên bản vận hành cần ghi kết quả thực tế và evidence ID từng ca; một YAML đẹp không thể thay test log.

Ba quyết định thiết kế của case:

1. **Tách đường phát triển mới khỏi báo cáo cũ.** Không chọn `MOCK_SALES_OLD` cho cloud development chỉ vì báo cáo key user đã chạy lâu. Hai đường có yêu cầu release khác nhau.
2. **Chốt grain và tập khóa trước khi thay view.** Bảy dòng, dấu tiền và A=120/B=130 là nền đối chiếu; chỉ so 250 sẽ bỏ lọt hai lỗi đã nêu.
3. **Không mở rộng quyết định sang delta.** Trích xuất có source, chế độ và kết nối riêng; E-02 không cung cấp bằng chứng đó.

### 6.4. Ma trận nghiệm thu và nhánh ngoại lệ

| Ca | Đầu vào/hành động trong môi trường thử được phép | Kết quả kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| T01 | Kiểm `MOCK_SALES_NEW` trên đúng QAS-C | C1 và đúng hai visibility theo E-02; phần tử cần dùng khớp | Định danh hệ, ảnh/tab/metadata và thời điểm |
| T02 | Đối chiếu R1 qua từng đường model | 7 khóa, A=120/B=130/tổng 250; FI raw −250 không bị đảo hai lần | Tập khóa nguồn–đích và bảng số |
| T03 | Nguồn có L5/L6, đích bỏ cả cặp | Tổng vẫn 250 nhưng ca chi tiết không đạt | Hai khóa thiếu và đường truy vết |
| T04 | Chạy lại cùng input, cùng phiên bản dữ liệu | Vẫn 7 khóa; không thành 14 dòng hoặc tổng 500 | Bằng chứng replay và khóa nhận diện |
| T05 | Dùng U-A chỉ được công ty A | Thấy 120 và đúng L1/L2/L3 nếu có quyền chi tiết; không lộ tổng 250 | Bảng kết quả theo người và ca từ chối |
| T06 | Dùng U-0 không có quyền tập được bảo vệ | Không lộ các dòng, total hoặc export của tập đó | Kết quả cả tổng/chi tiết/đường tải được phép thử |
| T07 | Thêm L8 của A, posting 30/11, FI +10, đến sau cutoff R1 | Bản mới R2 có 8 khóa, A=110/B=130/tổng 240; không ghi đè R1 | Hai cutoff, dòng chênh −10 và phiên bản công bố |
| T08 | Yêu cầu đổi từ nội bộ sang delta extraction | Không lấy biên bản C1 làm PASS; mở phiếu kiểm riêng | Khoảng thiếu source/chế độ/connection và owner |

Nhánh sau nâng cấp: nếu một phần tử đang dùng đổi sang deprecated, mở lại phiếu ở cấp phần tử, đọc kế nhiệm và chạy lại tập kiểm soát. Không tự đánh rớt mọi consumer ngay khi thấy thông báo; cũng không giữ nhãn “đã kiểm” vô hạn sau thay đổi. Với nội dung hiện hữu, lịch chuyển cần dựa cả hướng dẫn lifecycle lẫn mức ảnh hưởng.

## 7. Giữ kết luận có phạm vi và quản lý thay đổi

Một quyết định tốt có ba lớp: **được phép/được phát hành cho cách dùng**, **đúng ngữ nghĩa đầu ra** và **đã có bằng chứng vận hành qua đường dùng**. Không chấp nhận lớp cuối che thiếu lớp đầu. Cũng không coi release gate đã qua là lý do bỏ qua đối soát.

| Thay đổi | Điều cần kiểm lại | Điều không làm tự động |
|---|---|---|
| Edition/release của hệ đích đổi | Object availability, contract, visibility, lifecycle và hành vi tiêu thụ | Sao chép kết luận DEV cũ sang PRD mới |
| Đổi key user sang developer | API State/phạm vi dùng và cách thực thi tương ứng | Dùng ảnh Key User Released để duyệt cloud development |
| Chuyển sang API từ xa | Đúng service/API, contract, cấu hình và quyền | Tự expose một view nền chỉ vì có C1 |
| Thêm delta hoặc nền tảng kho khác | Source hỗ trợ, load type, dữ liệu xóa/thay đổi, recovery và đối soát | Gắn nhãn delta từ việc full load thành công |
| Thêm trường/association | Release/lifecycle từng phần cần dùng, grain và tác động join | Coi view Released nghĩa là trường mới an toàn |
| Đổi role hoặc phạm vi công ty | Tập tham chiếu theo danh tính, tổng/chi tiết/export | Đòi mọi tài khoản phải thấy tổng giống admin |

Dùng evidence ID và lưu phiên bản phiếu; ghi rõ quyết định nào thay thế quyết định nào. Bản cũ vẫn cần để giải thích báo cáo đã công bố, nhưng không nên trình bày như trạng thái hiện tại. Khi số liệu thay đổi, phân biệt thay đổi dữ liệu, thay đổi ngữ nghĩa và thay đổi quyền trước khi quy lỗi cho successor.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi “Released” không ghi tên cột | Key user status bị dùng cho developer | Ghi contract và cả visibility cần dùng, kèm ảnh đủ ngữ cảnh |
| View preview được nên chọn cho sản xuất | Chưa rõ API/lifecycle và đường dùng | Mở cổng release, capability, ngữ nghĩa và quyền riêng |
| C2 được hiểu là C1 mạnh hơn | Dựa vào view nền ngoài phạm vi tái sử dụng | Chọn đúng remote service hoặc xác minh C1 độc lập |
| Capability extraction được hiểu là delta luôn sẵn | Cam kết đồng bộ mà chưa kiểm source/load type | Xác minh chế độ và connection đích, thử thay đổi/xóa/replay |
| Chỉ kiểm view, bỏ trường deprecated | Đầu ra lệ thuộc phần tử đang cần chuyển | Lập danh mục phần tử được dùng và kế nhiệm có kiểm thử |
| Thay old bằng successor vì tên gần giống | Grain, kỳ hoặc loại tiền bị đổi âm thầm | Mapping trường và kiểm khóa/dấu/subtotal/quyền trước khi chấp nhận |
| Chỉ so tổng 250 | Mất cặp L5/L6 hoặc sai A/B vẫn lọt | So tập khóa, số dòng, A=120/B=130 và trace từng ngoại lệ |
| Dùng tài liệu Latest của edition khác | Lựa chọn không tồn tại hoặc khác phạm vi hệ đích | Ghi edition/release trong SYS và kiểm tại chính môi trường dự kiến |
| Sửa API state của đối tượng SAP để vượt cổng | Quyết định không còn phản ánh hợp đồng nhà cung cấp | Ghi blocker, chọn nguồn được hỗ trợ; không thay trạng thái để hợp thức hóa |
| Admin thấy đủ nên bỏ ca U-0 | Dữ liệu tổng/chi tiết có thể bị lộ | Dùng người thử đúng phạm vi; kiểm cả export và điều hướng nếu có |

## 9. Bài thực hành

### Bài 1. Hai phạm vi phát hành, một yêu cầu chưa rõ

Phiếu SYS-R ghi cùng một hệ đích và release. Đối tượng giả lập V-A có C1 key user Released, cloud development Not Released, capability phù hợp tạo model; V-B có C1 Released cho cả hai, capability phù hợp nhưng chưa kiểm trường Currency. Nhóm yêu cầu custom CDS bằng key user ngay và dự kiến viết ABAP Cloud sau đó. Hãy lập bảng hai đường dùng, ứng viên, cổng đã qua/chưa qua, bằng chứng cần bổ sung và người xác nhận. Không kết luận V-B đã đạt nghiệp vụ khi Currency chưa kiểm.

### Bài 2. View kế nhiệm có tổng bằng nhau

Nguồn R1 của case gồm L1–L7, A=120/B=130/tổng 250. Đích S1 chỉ có L1/L2/L3/L4/L7 và cùng các subtotal; đích S2 có đủ 7 khóa nhưng L7 bị lặp thêm một hàng; đích S3 có 7 khóa, A=140/B=110/tổng 250. Tính số dòng/tổng của từng đích, chỉ ra điều kiện đạt bị vi phạm và đề xuất ít nhất ba bằng chứng hồi quy. Không cộng các lỗi ở ba đích với nhau.

### Bài 3. Deprecated trên một phần tử đang dùng

Một nội dung hiện hữu dùng view D-01 C1 key user Released. Trường phân loại cần dùng có thông báo Deprecated, có mô tả successor element nhưng hồ sơ chưa chứng minh mapping. Một thiết kế mới muốn dùng luôn D-01 theo cloud development; trạng thái cloud chưa biết. Hãy viết hai quyết định riêng cho nội dung hiện hữu và thiết kế mới, cùng bốn bước xác minh. Không tự tính ngày decommissioning và không tự gán cloud Released.

### Bài 4. Phê duyệt sau điều chỉnh và mở thêm đường dùng

R1 đã được chấp nhận ở bảy khóa, A=120/B=130/tổng 250. Sau cutoff xuất hiện L8 của A, posting 30/11, FI +10. Chủ sản phẩm đề nghị công bố R2 và dùng cùng view để nạp delta vào kho, nhưng chỉ có bằng chứng C1 cho model. Viết biên bản ngắn gồm: bảng R1/R2, điều kiện công bố, hai bằng chứng số liệu/quyền cần lưu và quyết định riêng cho delta. Nêu rõ việc U-0 không thấy dữ liệu không được diễn giải thành doanh thu 0.

## 10. Câu hỏi tự kiểm tra

1. Một view có C1 key user Released có đủ để dùng trong ABAP Cloud không? Thiếu thông tin nào?
2. Vì sao tồn tại trong View Browser và truy vấn ra dữ liệu vẫn chưa phải là phê duyệt dùng cho mọi mục đích?
3. Khi successor bỏ một cặp đảo net-zero nhưng total và subtotal giữ nguyên, có thể chấp nhận ngay không?
4. Deprecated có đồng nghĩa phải tắt mọi nội dung hiện hữu ngay trong ngày kiểm không? Cần đọc thêm gì?
5. C1, capability extraction và full load thành công đã chứng minh delta đúng qua kết nối đích chưa? Vì sao?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** Có thể trình bày bảng sau; mỗi cổng nghiệp vụ/quyền vẫn cần kết quả thực tế:

| Đường dùng | V-A | V-B | Khoảng thiếu và người xác nhận |
|---|---|---|---|
| Key user custom model hiện tại | Qua release và capability theo giả định; chưa phải PASS toàn bộ | Qua release/capability, chưa kiểm Currency | Chủ chỉ tiêu và chủ nguồn xác nhận currency role, grain, dấu, kỳ; đội quyền kiểm danh tính |
| ABAP Cloud dự kiến | Không đáp ứng C1 cloud-development Released theo dữ kiện | Qua cổng release, vẫn thiếu kiểm phần tử/ngữ nghĩa/đường thực thi | Developer owner xác nhận API state đúng hệ; chủ chỉ tiêu xác nhận Currency và kết quả |

Không dùng việc dự kiến có developer sau này để sửa trạng thái V-A. Nếu chọn V-B cho hai mục đích, quyết định phải liệt kê cả hai và giữ các điều kiện chưa qua.

**Bài 2.** S1 có 5 dòng, tổng 250; vi phạm hợp đồng bảy khóa/trace đảo. S2 có 8 dòng, B=180 và tổng 300 do L7 +50 bị cộng thêm. S3 có 7 dòng, tổng 250 nhưng sai phân bổ: A tăng 20, B giảm 20. Ba bằng chứng tối thiểu: tập khóa nguồn–đích với khóa thiếu/dư/trùng, bảng số A/B/toàn phạm vi và trace dấu/điều kiện theo từng dòng. Thêm ca replay và người thử theo quyền để không chỉ kiểm một ảnh admin. Nếu grain successor được thiết kế khác, phải phê duyệt hợp đồng và đường truy vết tương ứng thay vì giả định dữ liệu vật lý phải luôn giống nhau.

**Bài 3.** Hai quyết định phải được lưu riêng, không dùng một dòng “Released” để chốt cả hai:

| Đường dùng | Quyết định theo dữ kiện hiện có | Khoảng thiếu phải giao xử lý |
|---|---|---|
| Nội dung key user đang dùng D-01 | Mở đánh giá ảnh hưởng và kế hoạch chuyển trường; chưa có căn cứ yêu cầu tắt ngay | Chủ nội dung và chủ chỉ tiêu xác nhận mapping successor, mức ảnh hưởng và kế hoạch hồi quy |
| Thiết kế cloud development mới | Chưa phê duyệt reuse | Developer owner phải xác minh đúng cloud visibility, điều kiện landscape/công cụ và phần tử dự kiến; key user Released không thay thế |

Bốn bước xác minh tạo thành bộ bàn giao sau:

| Bước | Việc kiểm | Đầu ra cần lưu |
|---|---|---|
| 1 | Xác nhận edition/release, hệ và đúng view/phần tử | SYS, tên kỹ thuật, contract/visibility và thời điểm của bằng chứng |
| 2 | Đọc lifecycle, successor và planned decommissioning nếu được công bố | Trạng thái của trường, danh tính kế nhiệm và mốc có nguồn; ghi rõ chưa công bố nếu chưa có |
| 3 | Mapping trường cũ–mới rồi thử ngữ nghĩa/quyền | Grain, nhóm phân loại, số tiền theo nhóm, khóa thiếu/dư và kết quả người dùng đại diện |
| 4 | Chủ nội dung, kỹ thuật và nghiệp vụ chốt quyết định | Owner, khoảng thiếu, điều kiện chấp nhận, lịch chuyển do dự án duyệt và trigger kiểm lại |

Lý do chưa duyệt ngay là thiếu cả bằng chứng cloud visibility lẫn tương đương ngữ nghĩa của trường kế nhiệm. Ngày dự án dự kiến chuyển không được ghi thành ngày SAP decommission; nếu chưa có mốc SAP công bố thì không tự tính từ ngày kiểm.

**Bài 4.** Bảng phiên bản:

| Bản | Số khóa | A | B | Total | Căn cứ |
|---|---:|---:|---:|---:|---|
| R1 | 7 | 120 | 130 | 250 | Cutoff gốc, L1–L7 |
| R2 | 8 | 110 | 130 | 240 | Thêm L8, signed FI +10 nên revenue −10 |
| Chênh R2−R1 | +1 | −10 | 0 | −10 | Dòng L8 có khóa, ngày và dấu được xác minh |

Chỉ công bố R2 nếu quy trình chấp nhận điều chỉnh sau chốt, có người xác nhận nghiệp vụ và giữ R1 không bị ghi đè. Bằng chứng số liệu gồm tập khóa 8/so sánh 7→8 và bảng delta −10. Bằng chứng quyền gồm U-A chỉ thấy 110 cùng đúng chi tiết A nếu được cấp; U-0 không lộ total 240 hay các dòng. Kết quả U-0 là phạm vi bị bảo vệ, không phải phép đo doanh thu 0. Delta vào kho chưa được phê duyệt: mở phiếu riêng kiểm source/extraction mode/connection, xử lý xóa/thay đổi, nhận lại và reconciliation; không đổi trạng thái C1 để làm bằng chứng.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

**Câu 1.** Chưa. Phải kiểm C1 với visibility Use in Cloud Development của đúng đối tượng ở hệ đích; key user Released không thay thế. Vẫn còn capability, phần tử và các cổng nghiệp vụ/vận hành.

**Câu 2.** Khả năng nhìn thấy/chạy được chỉ chứng minh một thao tác với một danh tính và thời điểm. Nó không tự xác nhận contract, visibility, lifecycle hoặc đường dùng khác như API/extraction.

**Câu 3.** Chưa chấp nhận theo hợp đồng bảy dòng của case. Phải điều tra hai khóa thiếu và grain; net-zero chỉ che mất bằng chứng. Nếu thiết kế mới khác grain, cần hợp đồng và trace tương đương được chấp nhận rõ ràng.

**Câu 4.** Không mặc định. Đọc hướng dẫn lifecycle, phần tử bị ảnh hưởng, successor và planned decommissioning nếu được công bố; tách nội dung hiện hữu khỏi phát triển mới và lập kế hoạch chuyển có kiểm thử.

**Câu 5.** Chưa. Ba bằng chứng không mô tả đầy đủ load type và hành vi luồng delta đích. Phải kiểm thay đổi/xóa, nhận lại, lỗi giữa lượt nạp và đối soát đúng source–target trong phạm vi kết nối thực tế.

</details>

## 12. Checklist nghiệm thu phiếu sử dụng CDS

- [ ] Đã nêu đầu ra, kiểu sử dụng và đường tiêu thụ cụ thể, không chỉ tên nền tảng.
- [ ] Đã xác nhận edition/release và môi trường đích bằng evidence có thời điểm.
- [ ] Tên kỹ thuật/loại đối tượng trên bằng chứng khớp đúng ứng viên.
- [ ] Contract và visibility được ghi riêng; không dùng key user thay cloud development.
- [ ] Đã tách trạng thái của SAP-delivered view khỏi Published/Draft của custom content.
- [ ] Capability/modeling pattern phù hợp được ghi nhận mà không xem là quyền dữ liệu.
- [ ] Các phần tử và association cần dùng đã có kiểm tra ngữ nghĩa/lifecycle cần thiết.
- [ ] Deprecation/successor và mốc công bố được lưu đúng phạm vi; không tự tạo ngày ngừng.
- [ ] Grain, tập khóa, dấu, tiền tệ, ngày/kỳ và subtotal được đối chiếu từ chứng từ độc lập.
- [ ] Đã thử phạm vi người dùng, tổng/chi tiết/điều hướng/export liên quan, kể cả người không có quyền.
- [ ] Chuyển successor có ca net-zero, fanout, replay và thay đổi dữ liệu sau cutoff theo phạm vi yêu cầu.
- [ ] Phiếu ghi điều kiện chưa đạt, người xác nhận và trigger kiểm lại; không mở rộng sang delta/API chưa kiểm.

## 13. Ghi nhớ

Không hỏi chỉ một lần “CDS này đã Released chưa?”. Hãy hỏi “đối tượng và phần tử nào, ở hệ nào, được phát hành cho đường dùng nào, bằng chứng nghiệp vụ và quyền nào đã qua?”. Release đúng phạm vi là điều kiện nền; sản phẩm dữ liệu đáng tin còn cần grain, dấu, đối soát, thời điểm và trách nhiệm vận hành rõ ràng.

## Tài liệu tham khảo

Các nguồn dưới đây là SAP chính thức đã được kiểm tra về tiêu đề/phạm vi. Khi dùng cho một hệ thật, chọn đúng edition/release; link `Latest` không xác nhận trạng thái tại hệ đó.

1. [SAP — Released APIs, ABAP Development Tools](https://help.sap.com/docs/abap-cloud/abap-development-tools-user-guide/released-apis?locale=en-us): vị trí API State, release states và visibility; dùng để phân biệt trạng thái với mục đích sử dụng.
2. [SAP — Stability Contracts for CDS Views, S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/2e4edbede2f94fb7b7f6eac856c02b19.html?locale=en-US&state=PRODUCTION&version=2025.002): tổng quan C0/C1/C2; không áp dụng thao tác của nhánh này cho mọi edition.
3. [SAP — Stability Contract for System-Internal Use (C1)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/b6fe6846e9c7488e8c7e6d4289918fe3.html): phạm vi key user và cloud development; kiểm đúng visibility cần dùng.
4. [SAP — Stability Contract for Remote API Use (C2)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/f5d11edc58194da4b87febfe6fa84a43.html?locale=en-US): phân biệt đường remote service với việc tái sử dụng view nền trong hệ thống.
5. [SAP — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): đọc trạng thái, capability và thông tin deprecation/successor theo công cụ và phiên bản.
6. [SAP — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2025.002): tra ý nghĩa consumption scenario và modeling pattern, không dùng chúng thay release/authorization.
7. [SAP — Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US): đọc vòng đời ở cấp view/phần tử và thông tin planned decommissioning.
8. [SAP — SAP CDS View Deprecation Policy](https://help.sap.com/docs/business-accelerator-hub/sap-business-accelerator-hub/sap-cds-view-deprecation-policy?locale=en-US&version=Cloud): tra phạm vi chính sách và ngoại lệ thay vì tự suy thời hạn cho mọi view.
9. [SAP — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): tài liệu `I_DataExtractionEnabledView`, dùng để tìm bằng chứng extraction/initial/CDC theo hệ phù hợp, không thay kiểm thử connection đích.
