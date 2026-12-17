# Lập danh mục nguồn được hỗ trợ cho từng edition SAP

> **Trọng tâm bài học:** lập danh mục nguồn SAP có thể kiểm chứng theo đúng edition, release, object, đường đọc và consumer, thay vì chỉ đánh dấu tên nguồn là được hỗ trợ. **Nguyên tắc cốt lõi:** tách bằng chứng hỗ trợ sản phẩm, kết quả kiểm thử và mức phù hợp nghiệp vụ; chỉ chấp nhận một tuyến cho phạm vi đã chứng minh bằng khóa, số liệu, cập nhật và quyền.

## Mục tiêu học tập

1. Nhận diện edition, release và tổ hợp nguồn–consumer–tính năng cần kiểm chứng.
2. Phân biệt CDS extraction, ABAP SQL service, ODP, API nghiệp vụ và data product theo đường sử dụng thực tế.
3. Thiết kế hồ sơ danh mục giữ riêng bằng chứng hỗ trợ, kiểm thử, mức phù hợp và quyết định có phạm vi.
4. Tính và đối chiếu initial/cập nhật bằng tập khóa, số có dấu và đơn vị tiền của từng hệ thống.
5. Xử lý hồ sơ thiếu bằng chứng, không đạt độ mới, sai after-image hoặc thay đổi phiên bản mà không mở rộng quyền hay sửa số nguồn để ép khớp.

Một danh mục nguồn tốt không trả lời đơn giản “SAP có CDS hay OData không?”. Nó chỉ ra **hệ thống nào, edition và release nào, object nào, đi qua đường truy cập nào, tới consumer nào, cho yêu cầu nào**, kèm bằng chứng và giới hạn. Hai dòng có cùng tên CDS nhưng khác release hoặc khác đường đọc có thể dẫn tới hai quyết định triển khai khác nhau.

Bài học này hướng dẫn tạo danh mục đủ để nhóm phân tích, phát triển, quản trị SAP và bảo mật cùng sử dụng. Phạm vi là xác định, phân loại và kiểm chứng ứng viên nguồn; không hướng dẫn mở quyền diện rộng, sửa chứng từ sản xuất hay cấu hình một hệ thống SAP thật từ đầu. Các bộ số và mã bắt đầu bằng `EDU_` bên dưới là dữ liệu học tập tự thiết kế, **không phải tên CDS, DataSource, API, data product hoặc xác nhận hỗ trợ của SAP**.

## 1. “Được hỗ trợ” phải gắn với một tổ hợp cụ thể

### 1.1. Đơn vị cần quản lý không phải chỉ là tên object

Hãy coi một mục danh mục là tổ hợp:

```text
Hệ thống nguồn và client/tenant
+ edition, release và mức cập nhật
+ object nguồn cùng phiên bản/phạm vi phát hành
+ consumer và phiên bản liên quan
+ tính năng, giao thức và đường truy cập
+ chế độ đọc/cập nhật
+ phạm vi dữ liệu và danh tính thử nghiệm
```

Ví dụ, không gộp các mục sau thành một dòng “Nguồn doanh thu SAP”:

- Một CDS được phát hành cho extraction, đọc bằng replication flow vào SAP Datasphere.
- Một CDS view entity được công bố qua ABAP SQL service, đọc liên hợp vào SAP Datasphere.
- Một provider được consumer SAP BW/4HANA đọc qua ODP.
- Một API nghiệp vụ dùng đọc dữ liệu giao dịch theo hợp đồng API riêng.
- Một data product được cung cấp qua SAP Business Data Cloud và có điều kiện kích hoạt/tiêu thụ riêng.

Các đường này có thể liên quan cùng nghiệp vụ nhưng không vì vậy có cùng hạt, ngữ nghĩa, cơ chế thay đổi hoặc quyền truy cập. Nếu đổi consumer hay đổi đường đọc, cần một mục hoặc một phiên bản danh mục mới, không chỉ sửa ô ghi chú.

### 1.2. Bốn câu hỏi độc lập

| Câu hỏi | Bằng chứng cần có | Điều không được suy ra |
|---|---|---|
| Sản phẩm có hỗ trợ tổ hợp này không? | Tài liệu SAP đúng sản phẩm, edition, release và tính năng | Một bản demo thành công không thay thế điều kiện hỗ trợ |
| Hệ thống hiện tại đã sẵn sàng chưa? | Object tồn tại, prerequisites, kết nối và danh tính đúng phạm vi | Tên object có trong tài liệu không chứng minh tenant đã có |
| Dữ liệu có đáp ứng chỉ tiêu không? | Mapping, hạt/khóa, chứng từ, dấu, đơn vị, thời gian và đối chiếu | Hỗ trợ kỹ thuật không đảm bảo đúng số liệu kinh doanh |
| Có thể vận hành trong phạm vi đã chốt không? | Initial/delta theo yêu cầu, độ mới, phục hồi, quyền ở đích | Preview vài dòng không chứng minh một luồng vận hành đầy đủ |

Danh mục phải giữ được cả bốn câu trả lời. Một ứng viên có thể “có tài liệu hỗ trợ” nhưng vẫn chưa được chọn vì thiếu cấu hình, sai measure hoặc không đạt độ mới.

### 1.3. Ba nhầm lẫn cần loại bỏ ngay

**Có thể nhìn thấy không đồng nghĩa với có thể trích xuất theo đường đang chọn.** Một view hiện trong công cụ khám phá có thể được dùng cho truy vấn hoặc một mục đích khác. Cần kiểm chứng khả năng extraction của chính object, không suy từ tiền tố tên.

**Full không đồng nghĩa với delta.** Một nguồn đọc được toàn bộ không tự có khả năng cung cấp thay đổi theo cơ chế consumer cần. Nếu chưa xác minh, ghi “chưa xác minh delta”, không ghi “có delta” vì tên connector có chữ replication.

**Quyền tài khoản trích xuất không phải quyền của mọi người xem báo cáo.** Danh mục phải tách phạm vi được phép nạp vào vùng dữ liệu khỏi phạm vi được phép công bố cho từng người dùng ở BW/4HANA, Datasphere hoặc SAC.

## 2. Tách edition khỏi nơi đặt máy và tên connector

### 2.1. Hồ sơ môi trường tối thiểu

Trước khi tìm object, điền các thông tin sau bằng bằng chứng từ hệ thống hoặc hồ sơ quản trị được phép xem:

| Nhóm | Trường cần ghi | Lý do |
|---|---|---|
| Danh tính | Mã hệ thống nghiệp vụ, client hoặc tenant, môi trường DEV/QA/PRD | Không thử QA rồi mặc nhiên ký cho PRD |
| Sản phẩm | SAP S/4HANA Cloud Public Edition, Private Edition hoặc SAP S/4HANA on-premise | “Chạy trên cloud” chưa đủ xác định edition |
| Phiên bản | Release và mức cập nhật áp dụng; component/add-on khi đường đọc yêu cầu | Điều kiện hỗ trợ thường phụ thuộc phiên bản cụ thể |
| Consumer | Datasphere, BW/4HANA hoặc dịch vụ tiêu thụ đã chọn | Không sao chép điều kiện từ consumer khác |
| Khả năng sử dụng | Loại space/tính năng có trong phạm vi triển khai | Một tính năng có thể không áp dụng cho mọi kiểu không gian |
| Quản trị | Chủ hệ thống, chủ dữ liệu, người xác minh bảo mật và kết nối | Mỗi phần bằng chứng có đúng người chịu trách nhiệm |
| Thời điểm | Ngày kiểm chứng, phiên bản danh mục và tác nhân cần kiểm tra lại | Danh mục không phải danh sách đúng mãi mãi |

Không lưu mật khẩu, token, bí mật kết nối hoặc toàn bộ nội dung nhạy cảm vào danh mục. Với bằng chứng có dữ liệu riêng tư, chỉ giữ vị trí được kiểm soát và mô tả kết luận cần thiết cho người nhận.

### 2.2. Bản đồ tra cứu theo edition

Bảng này là **bản đồ bắt đầu tra cứu**, không phải ma trận cam kết rằng mọi object hoặc mọi phiên bản đều dùng được.

| Edition/phạm vi | Nơi bắt đầu tìm bằng chứng | Điều cần chốt ở từng ứng viên |
|---|---|---|
| S/4HANA Cloud Public Edition | Tài liệu Data Integration, danh mục CDS được phát hành và cấu hình giao tiếp tương ứng | Extraction capability, hợp đồng phát hành, full/delta và consumer cụ thể |
| S/4HANA Cloud Private Edition | Bộ tài liệu đúng release Private Edition và hướng dẫn của consumer | Object có trong release thực, prerequisites, cơ chế truy cập và trách nhiệm vận hành |
| S/4HANA on-premise | Tài liệu nguồn đúng release cùng tài liệu connector/ODP của consumer | Mức hỗ trợ nguồn, bản vá/add-on liên quan, mạng, quyền và tính năng dùng thực tế |
| BW/4HANA là nguồn trung gian | Tài liệu acquisition/consumption đúng vai trò BW và object được công bố | Đang lấy dữ liệu từ S/4 hay từ một mô hình BW đã biến đổi số liệu |
| Data product qua Business Data Cloud | Catalog và tài liệu sản phẩm/gói dữ liệu, formation và điều kiện kích hoạt | Nguồn gốc, hạt, phạm vi nguồn, tình trạng sẵn có và quyền tiêu thụ |

Với Public Edition, SAP mô tả lớp CDS extraction được phát hành, phân biệt khả năng full/delta và cung cấp cách khám phá trong View Browser/Business Accelerator Hub. Chỉ một phần CDS có khả năng extraction; “Released” không phải nhãn thay thế mọi capability. Xem [Data Integration của Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html).

Với Private Edition, không dùng một ảnh chụp danh sách nguồn của Public Edition làm bằng chứng tương đương. Chẳng hạn, SAP công bố một số CDS extraction ngành Utilities theo chính release Private Edition; điều đó cho thấy cần kiểm tra **từng object và phiên bản**, không phải suy rằng mọi CDS đều có cùng khả năng. Xem [ví dụ phát hành CDS extraction cho S/4HANA và Private Edition 2023 FPS02](https://help.sap.com/docs/PRODUCTS/f5d3e1005efd4e86acf9a65abf428082/26091435737c4a62b8e0695846f5ff8d.html?locale=en-US&version=2023.002).

Tên connector là nhãn tính năng của sản phẩm đích, không phải bằng chứng về mô hình triển khai của hệ thống nguồn. Với Private Edition, nhóm phải xác nhận đường kết nối được tài liệu của tổ hợp thực tế cho phép; không chọn “Cloud” chỉ vì máy nằm trên cloud, cũng không mặc định mọi đường on-premise đều có thể sử dụng.

## 3. Phân loại đúng loại nguồn và đường đọc

### 3.1. CDS extraction, query và API là những hồ sơ khác nhau

Với nhánh CDS extraction, cần ghi ít nhất:

- Technical ID được thấy trong hệ thống nguồn.
- Tình trạng phát hành và capability cho đường đang chọn.
- Chế độ full; chế độ delta và giới hạn nếu có.
- Hạt, khóa, trường tiền/số lượng và đơn vị tham chiếu.
- Bộ lọc, tham số, điều kiện làm một dòng xuất hiện hoặc biến mất.
- Consumer, provider/context hoặc container đúng với đường đọc.

`I_DataExtractionEnabledView` là một công cụ khám phá được SAP nêu trong một số bối cảnh ABAP/S/4HANA phù hợp phiên bản. Nó giúp kiểm tra khả năng extraction, không thay thế tài liệu consumer hay phép thử ngữ nghĩa của dự án. Xem [ABAP CDS Reader](https://help.sap.com/docs/r/97fce0b6d93e490fadec7e7021e9016e/Cloud/en-US/df331fcbeea244f887bb2ab90378e277.html).

Không yêu cầu một analytical query phải có cùng cơ chế với một extractor. Tương tự, một OData API nghiệp vụ có thể phục vụ tích hợp theo hợp đồng API riêng; muốn dùng cho tải hàng loạt hoặc cập nhật gia tăng, phải xác minh lại phân trang, lọc, giới hạn, cơ chế thay đổi và consumer. Không coi “có OData” là “có ODP delta”.

### 3.2. Ghi đường Datasphere ở cấp tính năng

Trong tài liệu SAP Datasphere hiện hành, **replication flow** và **remote table cho federation** là hai cách sử dụng cần phân biệt. Tài liệu kết nối S/4HANA Cloud mô tả các nguồn qua ABAP SQL service và CDS extraction; tài liệu cũng phân biệt các lựa chọn legacy. Vì khả năng thay đổi theo phiên bản, hồ sơ phải trỏ đúng mục tính năng, thay vì đóng đinh rằng một giao thức luôn chỉ hỗ trợ một kiểu tải. Xem [SAP S/4HANA Cloud Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a98e5ffdf47c44d9a845dca01a18bd82.html).

Với S/4HANA on-premise, tài liệu connector nêu các nhánh nguồn khác nhau và yêu cầu chuẩn bị tương ứng. Danh mục cần phân biệt CDS extraction, CDS qua SQL service và ODP context; không gộp chúng vì cùng kết nối được tới một hệ thống. Xem [SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html).

Một dòng danh mục nên thể hiện đường đi rõ như sau, với các tên object thật chỉ được điền sau kiểm chứng:

```text
SRC_SYSTEM / edition / release
  -> source object + service/provider/context
  -> connection type + feature
  -> access mode và load mode được kiểm chứng
  -> target object hoặc lớp dữ liệu tiêu thụ
```

Các điều kiện tối thiểu, release/security notes và yêu cầu bổ sung phải đối chiếu theo nguồn. Không lấy việc “Validate Connection” thành công làm bằng chứng rằng mọi object hoặc mọi chế độ tải đã sẵn sàng. Xem [SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html).

### 3.3. Tách đường vào BW/4HANA với đường vào Datasphere

ODP là hạ tầng có các loại provider và cơ chế khai thác tương ứng; BW/4HANA có tài liệu acquisition riêng. Bằng chứng một provider được BW/4HANA đọc qua ODP không tự chứng minh cùng object hoạt động với một tính năng Datasphere khác. Xem [Extracting and Replicating Data with ODP Framework](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/202710d1cee84333a4f4d593324bdf51.html).

Đối với Public Edition, bảng kiến trúc giao tiếp của SAP phân biệt consumer và communication scenario. Ví dụ, đường BW/4HANA được mô tả với `SAP_COM_0042`, còn các đường tích hợp khác có scenario riêng. Không sao chép scenario từ một hướng dẫn bất kỳ sang consumer đang triển khai. Xem [Architecture Overview for Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/36b7901040cb4c18b557ca9cc90a7002.html).

Danh mục ghi **tên scenario đã xác minh và phạm vi được cấp**, không ghi bí mật của communication user. Một số điều kiện chỉ người quản trị có quyền mới kiểm tra được; khi đó trạng thái là chờ bằng chứng, không phải yêu cầu mở tất cả quyền để dò nguồn.

### 3.4. Data product không phải alias của bảng nguồn

SAP Business Data Cloud có catalog và cơ chế tiêu thụ data product. Khi lựa chọn nhánh này, danh mục phải giữ định danh sản phẩm/gói, nguồn gốc, trạng thái và điều kiện truy cập, không chỉ tên CDS suy đoán phía sau. Xem [Catalog Concepts](https://help.sap.com/docs/business-data-cloud/governing-and-publishing-data-in-catalog/catalog-concepts).

Trong thiết kế của dự án, hãy hỏi thêm: sản phẩm có đúng hạt chứng từ không, có các trường cần đối chiếu không, phạm vi lịch sử ra sao, quyền và độ mới được bảo đảm theo hợp đồng nào? Một sản phẩm có tên gần với “Revenue” chưa chắc thay thế được bộ dòng dùng giải thích KPI cụ thể. Đây là đánh giá phù hợp của dự án, không phải kết luận chung rằng sản phẩm ấy kém hay không được hỗ trợ.

## 4. Quy trình xây dựng danh mục có bằng chứng

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và yêu cầu cập nhật"] --> B["Xác định edition và release thật"]
    B --> C["Tìm object và đường đọc ứng viên"]
    C --> D["Đối chiếu tài liệu SAP đúng tổ hợp"]
    D --> E{"Đủ bằng chứng hỗ trợ?"}
    E -- "Chưa" --> F["Giữ chờ và ghi chủ xử lý"]
    E -- "Có" --> G["Xác minh prerequisites và quyền"]
    G --> H["Thử giới hạn: khóa, số, cập nhật"]
    H --> I{"Đạt yêu cầu dự án?"}
    I -- "Không" --> J["Loại cho phạm vi này hoặc sửa hồ sơ"]
    I -- "Có" --> K["Phê duyệt có phạm vi và giới hạn"]
    K --> L["Theo dõi thay đổi và kiểm chứng lại"]
```

### 4.1. Chốt yêu cầu trước khi tìm tên nguồn

Một yêu cầu “có doanh thu” chưa đủ. Phiếu yêu cầu nên nói rõ:

- Đang đọc phát sinh, số dư, kế hoạch hay một số đã biến đổi.
- Cần dòng chứng từ hay tổng theo kỳ/công ty.
- Ngày nào quyết định kỳ báo cáo; ngày nào thể hiện cập nhật.
- Tiền nguồn, tiền công ty hoặc tiền báo cáo; có quy đổi ở đâu.
- Phạm vi tổ chức và lịch sử cần giữ.
- Yêu cầu initial load, cập nhật tiếp theo, độ mới và xử lý điều chỉnh.
- Các nhóm người dùng được phép xem tổng, chi tiết và export.

Chỉ sau đó mới đánh giá nguồn full hằng ngày có đáp ứng không, hay cần một đường delta đã được hỗ trợ và kiểm chứng.

### 4.2. Lập danh sách ứng viên, chưa ký “dùng được”

Tìm từ tài liệu SAP đúng phiên bản, công cụ khám phá được cấp quyền và hồ sơ nguồn đã có. Giữ nguyên technical ID, không viết lại theo trí nhớ. Nếu tài liệu “latest” khác release hiện tại, dùng nó để biết có khả năng mới rồi chuyển sang tài liệu release phù hợp trước khi kết luận.

Lưu cả nguồn bị loại và lý do. Nếu chỉ giữ ba nguồn được chọn, nhóm tiếp theo có thể lặp lại việc thử một query không đúng mục đích hoặc một đường đọc không đạt độ mới.

### 4.3. Xác minh prerequisites theo đúng đường đọc

Chia thành các nhóm kiểm tra:

1. **Sản phẩm:** release, tính năng, giới hạn và ghi chú áp dụng.
2. **Nguồn:** object thật, capability, publication/service/provider và tham số.
3. **Kết nối:** mạng, cơ chế xác thực và hạ tầng được tài liệu yêu cầu.
4. **Phạm vi quyền:** danh tính trích xuất và dữ liệu được phép lấy.
5. **Consumer:** loại object đích, load mode và cách áp dụng thay đổi.

Không tự đánh dấu PASS nếu một mục đang nằm ở đội khác. Ghi rõ người cần cung cấp bằng chứng, điều kiện còn thiếu và quyết định bị chặn.

### 4.4. Kiểm chứng bằng một lát cắt nghiệp vụ đủ phân biệt lỗi

Phép thử không cần quét toàn bộ dữ liệu sản xuất. Chọn dữ liệu được phép, có khóa và số kỳ vọng độc lập:

- Một dòng dương và một dòng âm.
- Hai hệ thống có cùng số chứng từ để thử khóa nguồn.
- Một thay đổi không làm đổi tiền, nhằm phát hiện nhân bản after-image.
- Một khoản điều chỉnh đến sau snapshot đầu.
- Hai phạm vi quyền khác nhau.

Các thay đổi trong môi trường thử phải do quy trình được phép tạo ra. Người lập danh mục chỉ ghi nhận bằng chứng, không tự sửa bút toán thật để làm một ca kiểm thử.

### 4.5. Giữ ba trục trạng thái, không ép thành một ô “Supported”

Các giá trị dưới đây là **quy ước hồ sơ của bài học**, không phải trạng thái chuẩn của SAP:

| Trục | Ví dụ giá trị | Cách dùng |
|---|---|---|
| `support_evidence` | MATCHED / UNVERIFIED / NOT_APPLICABLE_FOR_ROUTE | Tài liệu có khớp tổ hợp đang xét không |
| `verification` | NOT_RUN / PASS / FAIL / BLOCKED | Phép thử cần thiết đã được thực hiện ra sao |
| `fitness` | FIT / NOT_FIT / UNDECIDED | Có thỏa yêu cầu cụ thể không |
| `decision` | ADMIT_FOR_SCOPE / HOLD / REJECT_FOR_SCOPE | Quyết định của dự án, có chủ phê duyệt |

Một nguồn `MATCHED + PASS + NOT_FIT` hoàn toàn có thể tồn tại: tải full chạy đúng nhưng mất 18 phút trong khi yêu cầu độ mới tối đa 15 phút. Không sửa `support_evidence` thành “không được SAP hỗ trợ”; điều thất bại là mức phù hợp cho yêu cầu này.

### 4.6. Kiểm chứng lại khi có thay đổi

Tạo tác nhân kiểm tra lại cho: nâng release, đổi object hoặc mapping, deprecation/thay thế, đổi consumer/tính năng, đổi danh tính/quyền, thêm công ty, tăng khối lượng lớn, đổi yêu cầu độ mới hoặc phát hiện sai lệch.

Không ghi “đã kiểm tra tháng trước” để vượt qua một nâng cấp hôm nay. Đồng thời, không xóa bằng chứng cũ: giữ phiên bản cũ để hiểu quyết định trước đây, nhưng đánh dấu phạm vi nào cần kiểm chứng lại.

## 5. Cấu trúc hồ sơ danh mục có thể bàn giao

### 5.1. Tách bảng môi trường, bảng tuyến nguồn và bằng chứng

Một bảng quá rộng thường bị điền sơ sài. Có thể tổ chức thành ba phần liên kết:

**Bảng môi trường:** mã hệ thống, edition, release, client/tenant, môi trường, chủ quản trị.

**Bảng tuyến nguồn:** mã dòng danh mục, yêu cầu liên quan, source object, consumer, tính năng, load mode, hạt/khóa, trường ngữ nghĩa, trạng thái và quyết định.

**Hồ sơ bằng chứng:** tài liệu SAP đúng phiên bản, ngày kiểm tra, prerequisites, quan sát runtime, bộ khóa/số kỳ vọng và người phê duyệt. Chỉ chia sẻ bằng chứng tới người có quyền xem.

### 5.2. Các trường không được bỏ trống bằng suy đoán

| Nhóm | Nội dung phải rõ | Nếu chưa có |
|---|---|---|
| Nhận diện | SourceSystemID, edition, release, client/tenant | Chưa cho triển khai |
| Đường đọc | Object, provider/service/context, consumer và feature | Không dùng tên connector chung để thay |
| Khả năng cập nhật | Full, delta, loại thay đổi, giới hạn, hành vi xóa nếu liên quan | Ghi UNVERIFIED và chặn yêu cầu phụ thuộc |
| Ngữ nghĩa | Mức chi tiết, khóa, amount–currency, quantity–unit, vai trò ngày | Chưa đủ điều kiện nghiệm thu chỉ tiêu |
| Quyền | Danh tính trích xuất, phạm vi nguồn, lớp kiểm soát ở đích | Không mặc định giữ nguyên quyền người dùng nguồn |
| Chất lượng | Số dòng/khóa, số âm, so nguồn, ngoại lệ | Không chỉ lưu ảnh “connection valid” |
| Vận hành | Độ mới quan sát, tải lại, phục hồi và giới hạn đã kiểm tra | Không hứa SLA từ một lần preview |
| Quyết định | Ai chấp nhận, cho phạm vi nào, điều kiện và ngày kiểm tra lại | Giữ HOLD |

### 5.3. Ví dụ một phiếu tuyến nguồn đã điền

Phiếu sau thuộc tình huống học tập ở mục 6. Mọi mã bằng chứng và quan sát trong phiếu đều là mô phỏng, không phải log từ một SAP tenant thật.

```yaml
catalog_entry: CAT-EDU-01
requirement: R1
source_system: PUB-A
edition: SAP S/4HANA Cloud Public Edition
source_release_evidence: ENV-PUB-01
source_object: EDU_P_ITEM
consumer: SAP Datasphere
feature: replication flow
route_evidence: DOC-PUB-EXT-01
load_contract: initial_then_supported_delta
semantic_contract: NET_SIGNED_V1
row_key_contract: CANONICAL_KEY_V1
money_contract: signed_amount_with_document_currency
source_scope: company_1000
source_identity_evidence: SEC-EXTRACT-PUB-01
target_access_evidence: SEC-TARGET-PUB-01
support_evidence: MATCHED
verification: PASS
fitness: FIT
decision: ADMIT_FOR_SCOPE
approved_scope: R1_fixture_and_defined_change_classes
verification_evidence: POC-PUB-S0-S1
physical_delete_behavior: not_in_R1_scope_no_general_claim
recheck_triggers:
  - source_release_or_object_change
  - consumer_feature_or_authorization_change
  - new_change_class_or_business_scope
```

`ENV-PUB-01` là tham chiếu tới hồ sơ môi trường đã chứa release thật trong dự án; không phải một release SAP. Nếu phiếu thật không mở được bằng chứng này hoặc không biết release nào đã được xác minh, không được giữ quyết định `ADMIT_FOR_SCOPE` chỉ vì mẫu điền sẵn như vậy.

## 6. Ví dụ hoàn chỉnh: danh mục cho ba hệ thống và nhiều đường đọc

### 6.1. Yêu cầu và dữ kiện mô phỏng

Nhóm cần danh mục cho yêu cầu **R1: phát sinh hóa đơn thuần có dấu, truy về dòng chứng từ, cập nhật trong tối đa 15 phút**. Kho hiện có dùng Datasphere cho một số nguồn và BW/4HANA cho một số nguồn khác. Bài chỉ nghiệm thu **danh mục và phép đối chiếu nguồn**; chưa tuyên bố đã dựng một báo cáo hợp nhất production.

Dữ liệu được đọc theo tiền chứng từ, không quy đổi trong bài. Có ba môi trường:

| Hệ thống | Edition | Phạm vi | Bằng chứng môi trường mô phỏng |
|---|---|---|---|
| PUB-A | S/4HANA Cloud Public Edition | Công ty 1000 | ENV-PUB-01: edition/release đã nhận diện, đường R1 có tài liệu tương ứng |
| PRV-B | S/4HANA Cloud Private Edition | Công ty 2000 | ENV-PRV-01: release/stack và prerequisites của đường BW đã kiểm chứng |
| OP-C | S/4HANA on-premise | Công ty 3000 | ENV-OP-01: release/stack và prerequisites cho từng đường được ghi riêng |

Những hồ sơ này là **đầu vào giả định của bài tập**, không khẳng định một release cụ thể có một object tên `EDU_`. Khi áp dụng thật, phải thay toàn bộ bằng bằng chứng đúng hệ thống.

Hợp đồng R1 quy định:

- Nhận cả dòng dương và dòng âm thuộc phạm vi đã chốt.
- Giữ đầy đủ khóa chuẩn hóa của fixture: hệ thống, loại object, công ty, năm, số chứng từ, số dòng. Đây là khóa của tình huống, **không phải tuyên bố về khóa chuẩn mọi CDS SAP**.
- Chuẩn hóa nguồn vào một trạng thái dòng cuối cùng; không cộng lặp bản ảnh mới của cùng khóa.
- Điều chỉnh tiền trong fixture được ghi bằng dòng có dấu mới; không yêu cầu xóa vật lý chứng từ đã ghi nhận. Hành vi xóa vật lý phải được quản lý riêng và không được hứa nếu chưa xác minh.
- Đường đã chọn phải có bằng chứng về chế độ cập nhật được hỗ trợ, cùng phép thử các loại thay đổi R1 cần.
- Người `U_PUB` chỉ xem PUB-A; `U_GROUP` được duyệt cho cả ba hệ thống. Danh tính nạp dữ liệu là hồ sơ quyền khác, không phải hai người dùng này.

### 6.2. Bộ chứng từ tại S0

S0 được chốt lúc **03/01/2027 08:00 UTC+07:00**. Bảng này là tập dữ liệu đầy đủ của phép thử, không phải mẫu ước lượng tổng sản xuất. Tất cả dòng có `ObjectKind=INVOICE`, năm 2027, số dòng `010`; mã P/V/O là nhãn dễ đọc, không thay khóa.

| Nhãn | Hệ thống | Công ty | Số chứng từ | Số tiền có dấu | Tiền | Nhóm |
|---|---|---|---|---:|---|---|
| P01 | PUB-A | 1000 | 00900001 | 1000.00 | EUR | A |
| P02 | PUB-A | 1000 | 00900002 | -200.00 | EUR | A |
| P03 | PUB-A | 1000 | 00900003 | 300.00 | EUR | B |
| V01 | PRV-B | 2000 | 00900001 | 900.00 | USD | A |
| V02 | PRV-B | 2000 | 00900004 | -100.00 | USD | B |
| O01 | OP-C | 3000 | 00700001 | 10000000 | VND | A |
| O02 | OP-C | 3000 | 00700002 | 2500000 | VND | B |
| O03 | OP-C | 3000 | 00700003 | -500000 | VND | B |

Các số kiểm soát độc lập:

```text
PUB-A: 3 khóa, 1000 - 200 + 300 = 1100.00 EUR
PRV-B: 2 khóa,  900 - 100       =  800.00 USD
OP-C : 3 khóa, 10000000 + 2500000 - 500000 = 12000000 VND
Toàn tập: 8 khóa, không có một tổng tiền chung giữa EUR/USD/VND.
```

P01 và V01 có cùng số chứng từ và số dòng. Nếu bỏ SourceSystemID, công ty và các thành phần cần thiết khỏi khóa chuẩn hóa, có thể gộp hoặc đè dữ liệu. “Số chứng từ không trống” không phải tiêu chí khóa đủ.

### 6.3. Biến động S0 → S1

S1 chốt lúc **08:15 cùng ngày và cùng múi giờ**. Các biến động được cung cấp sẵn để học cách nghiệm thu, không phải chỉ thị sửa dữ liệu nguồn thật:

| Biến động | Thời điểm thay đổi nguồn | Nội dung | Quan sát đích mô phỏng ở đường được chọn |
|---|---|---|---|
| P04 | 08:02 | Thêm PUB-A/1000, chứng từ 00900005/010, +150.00 EUR, nhóm C | Có lúc 08:10: độ trễ 8 phút |
| P03 | 08:04 | Cùng khóa và 300.00 EUR, đổi nhóm B thành C | Trạng thái mới có lúc 08:11: 7 phút, không thêm dòng tiền |
| V03 | 08:03 | Thêm PRV-B/2000, chứng từ 00900006/010, -50.00 USD, nhóm B | Có lúc 08:13: 10 phút |
| O04 | 08:01 | Thêm OP-C/3000, chứng từ 00700004/010, +500000 VND, nhóm A | Có lúc 08:12: 11 phút |

Kết quả tại S1 phải là:

- PUB-A: **4 khóa, 1250.00 EUR**; nhóm A 800, nhóm B không còn dòng, nhóm C 450 EUR.
- PRV-B: **3 khóa, 750.00 USD**.
- OP-C: **4 khóa, 12500000 VND**.
- Toàn tập: **11 khóa**; P03 chỉ một trạng thái hiện hành trong bảng cuối, không thêm 300 vào tổng lần nữa.
- `U_PUB`: chỉ P01–P04, 4 khóa và 1250 EUR; không lộ khóa của PRV-B/OP-C qua chi tiết hoặc export.

Một đường chỉ append mọi after-image sẽ làm PUB-A thành 1550 EUR sau khi cộng P03 lần hai. Lỗi đó có thể nằm ở cách áp dụng thay đổi tại đích, không chứng minh bản thân connector không được sản phẩm hỗ trợ.

### 6.4. Danh mục ứng viên và quyết định

Bảng dưới đã có **quan sát mô phỏng** để người học thực hiện phân loại. Tên `EDU_` là alias trong bài; khi làm thật phải ghi technical ID đã được xác minh, không tìm các tên này trong SAP.

| Mã | Tuyến ứng viên | Bằng chứng hỗ trợ và thử nghiệm đã cho | Quyết định R1 |
|---|---|---|---|
| C01 | PUB-A / EDU_P_ITEM → Datasphere replication flow, nhánh CDS extraction | Tài liệu đúng tổ hợp; full/delta cần dùng đã xác minh; S0/S1 đúng khóa/số; độ trễ lớn nhất 8 phút | ADMIT_FOR_SCOPE |
| C02 | PUB-A / EDU_P_QUERY → cùng feature | Chỉ có bằng chứng query phục vụ phân tích; chưa chứng minh khả năng extraction cho đường này | HOLD, không chọn thay C01 |
| C03 | PUB-A / EDU_P_ODATA → đường API nghiệp vụ | Có hợp đồng đọc API; mới chứng minh đọc full, chưa chứng minh cập nhật và độ mới R1 | HOLD cho R1; không kết luận API không dùng được cho mọi nhu cầu |
| C04 | PUB-A / EDU_P_TABLE → truy cập DB trực tiếp do người thiết kế tự đề xuất | Không có đường truy cập được phê duyệt/hỗ trợ trong hồ sơ đang xét | REJECT_FOR_SCOPE; không tìm cách vượt hạn chế |
| C05 | PRV-B / EDU_V_ITEM → BW/4HANA, provider qua ODP đúng hồ sơ | Tài liệu nguồn/consumer khớp; prerequisites đạt; S0/S1 đúng; độ trễ 10 phút | ADMIT_FOR_SCOPE |
| C06 | PRV-B / EDU_V_SQL → Datasphere, nhánh SQL service | Mới xác minh federation theo tài liệu và phép đọc live; chưa có bằng chứng cho chế độ nạp/cập nhật R1 đề xuất | HOLD cho tuyến nạp này; không tuyên bố SQL service nói chung không hỗ trợ replication |
| C07 | OP-C / EDU_O_ITEM → Datasphere, chế độ full đã thử | Tổ hợp full có tài liệu và đọc đúng; một lượt full tối thiểu 18 phút, chưa có delta đã kiểm chứng | REJECT_FOR_SCOPE vì không đạt 15 phút |
| C08 | OP-C / EDU_O_GROSS → BW/4HANA qua ODP | Đường đọc được hỗ trợ; phép thử cho 12800000 VND vì trường tiền không phải net signed R1 | REJECT_FOR_SCOPE do ngữ nghĩa, không đổi thành lỗi hỗ trợ sản phẩm |
| C09 | Gói/data product EDU_DP_REVENUE qua BDC | Mới có thông tin catalog; chưa xác minh nguồn gốc/phạm vi hạt, điều kiện kích hoạt và quyền tiêu thụ | HOLD; giữ như lựa chọn cần thẩm định riêng |
| C10 | OP-C / EDU_O_NET → BW/4HANA qua ODP | Đúng tài liệu/điều kiện; net signed giữ đủ khóa; S0/S1 đúng; độ trễ 11 phút | ADMIT_FOR_SCOPE |

Kết quả bàn giao không phải “Public dùng CDS, Private dùng ODP, on-premise dùng bảng”. Kết quả là **C01, C05, C10 được chấp nhận cho R1 với các bằng chứng đã nêu**. Những cách khác được giữ cùng lý do và điều kiện xem lại. Bài không suy rộng lựa chọn mô phỏng thành kiến trúc bắt buộc cho từng edition.

### 6.5. Bốn quyết định thiết kế và lý do

1. **Quản lý theo tuyến, không theo tên object.** C05 đạt không làm C06 tự đạt. Đường đọc, consumer và load contract khác nhau nên cần bằng chứng riêng.
2. **Tách trạng thái hỗ trợ khỏi mức phù hợp.** C07 đọc đúng và có tài liệu cho full nhưng không thỏa độ mới. C08 có đường đọc hợp lệ nhưng sai measure. Hai lỗi này phải có chủ xử lý khác nhau.
3. **Đối chiếu số cùng tập khóa và trạng thái dòng.** S0/S1 kiểm tra cả dòng âm, trùng số chứng từ giữa hệ thống và after-image không đổi tiền. Một tổng tình cờ gần đúng không đủ.
4. **Không biến tài khoản nạp thành mô hình quyền báo cáo.** Dữ liệu đi vào kho theo phạm vi được duyệt; kết quả U_PUB phải được kiểm tra ở lớp tiêu thụ. Không cho U_PUB xem tổng toàn nhóm rồi giấu bảng chi tiết để “khớp KPI”.

### 6.6. Hồ sơ nghiệm thu đầu-cuối và nhánh ngoại lệ

| Cổng | Đầu vào và thao tác | Kết quả bắt buộc |
|---|---|---|
| G1 — nhận diện | Mở ENV-PUB/PRV/OP và hồ sơ consumer | Khớp hệ thống, edition, release và môi trường của từng tuyến; không dùng bằng chứng QA cho PRD |
| G2 — hỗ trợ | Đối chiếu DOC và prerequisites của C01/C05/C10 | Đúng object, đường đọc, load mode và phạm vi yêu cầu; thiếu một điều kiện thì HOLD |
| G3 — initial | Đọc S0 theo phạm vi được duyệt | 3/2/3 khóa; 1100 EUR, 800 USD, 12000000 VND; không có tổng đa tiền chung |
| G4 — thay đổi | Áp dụng các biến động S1 theo contract nguồn/đích | 4/3/4 khóa; 1250 EUR, 750 USD, 12500000 VND; P03 không bị cộng lần nữa |
| G5 — độ mới | So thời điểm nguồn với thời điểm quan sát đích cho từng thay đổi | Lớn nhất 8/10/11 phút ở ba tuyến đã chọn, trong giới hạn 15 phút của fixture |
| G6 — quyền | U_PUB đọc tổng, chi tiết và export tại S1 | Chỉ 4 khóa PUB-A và 1250 EUR; không có khóa nguồn khác |
| G7 — bàn giao | Xem lại trạng thái, giới hạn, chủ phê duyệt và tác nhân kiểm chứng lại | C01/C05/C10 có phạm vi; C02/C03/C06/C09 chưa được triển khai như tuyến đạt R1 |

**Ngoại lệ 1: thiếu bằng chứng release của PRV-B.** Dù C05 từng đọc đúng S0, nếu không xác định được release/stack tương ứng, đổi quyết định sang HOLD; không lấy kết quả số học thay bằng chứng hỗ trợ. Chủ quản trị xác minh môi trường, sau đó đánh giá lại điều kiện áp dụng và các ca bị ảnh hưởng.

**Ngoại lệ 2: thử lại S1 nhận 1550 EUR.** Giữ log thay đổi, khóa P03 và mapping đích. So bản ảnh/operation với hợp đồng của tuyến, sửa cách cập nhật được phép rồi thử lại về 1250 EUR và 4 khóa; không xóa dòng âm, giảm tiền nguồn hay thêm một dòng điều chỉnh -300 để che lỗi.

**Ngoại lệ 3: nguồn ngừng bảo đảm lịch sử không bị xóa.** Giới hạn R1 ban đầu không còn đủ. Dừng việc khẳng định danh mục đáp ứng đầy đủ, xác minh semantics xóa theo nguồn/consumer và bổ sung ca thử hoặc chọn chiến lược khác được hỗ trợ. Không suy rằng mọi extractor sẽ gửi tombstone giống nhau.

Chỉ G1–G7 đạt trong phạm vi fixture mới được kết luận bài thực hành danh mục đạt. Khi triển khai thật, phải thay quan sát mô phỏng bằng runtime evidence và phê duyệt tương ứng; không sao chép sẵn nhãn PASS vào hồ sơ sản xuất.

**Phiếu kết luận mẫu `CAT-R1-V1`:** hồ sơ đầu ra giữ đủ mười ứng viên và các quyết định ở mục 6.4, không chỉ ba tuyến được chọn. Với đầu vào mô phỏng đã cho, G3 quan sát đúng 8 khóa ở S0, G4 đúng 11 khóa ở S1 và không có P03 thứ hai; G5 có độ trễ lớn nhất lần lượt 8/10/11 phút; G6 chỉ trả bốn khóa PUB-A cho U_PUB. Người lập danh mục ghi **PASS đối chiếu fixture** cho C01/C05/C10, bàn giao contract R1 cùng tham chiếu bằng chứng môi trường, quyền và các loại thay đổi đã thử. C02/C03/C06/C09 vẫn HOLD; C04/C07/C08 bị loại cho phạm vi R1 với lý do riêng. Đây không phải quyết định rằng mọi tuyến thuộc cùng edition đã được phê duyệt.

**Điều kiện ký và giới hạn:** người xác nhận môi trường chịu trách nhiệm G1/G2; người kiểm thử xác nhận G3–G6; chủ yêu cầu nhận phạm vi và giới hạn tại G7. Vai trò này là phân công của tình huống, không phải role SAP mặc định. Phiếu chưa ký cho production, chưa xác nhận hiệu năng khi tăng khối lượng và chưa xác nhận xóa vật lý. Nếu PRV-B thiếu hồ sơ release hoặc PUB-A trả 1550 EUR, phiếu phải ghi HOLD hoặc FAIL theo nhánh ngoại lệ tương ứng và chặn việc dùng tuyến đó như đã đạt R1. Khi sửa, giữ quan sát cũ, ghi bằng chứng mới và thử lại những cổng bị ảnh hưởng; không chỉ đổi nhãn kết luận.

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả hoặc dấu hiệu | Cách sửa cụ thể |
|---|---|---|
| Ghi “S/4 Cloud” mà không tách Public/Private | Dùng sai tài liệu hoặc giả định sai quyền truy cập | Nhận diện sản phẩm từ hồ sơ hệ thống, ghi edition/release và người xác minh |
| Mỗi tên CDS chỉ có một dòng Supported | Một đường đọc đạt làm các đường khác bị chấp nhận nhầm | Tách theo source–consumer–feature–load mode |
| Thấy Released là kết luận có extraction và delta | Chọn query hoặc view không có capability cần thiết | Kiểm tra hợp đồng phát hành, extraction capability và chế độ cụ thể |
| Copy communication scenario từ consumer khác | Kết nối hoặc phạm vi authorization không khớp | Đối chiếu tài liệu kiến trúc giao tiếp của đúng consumer/release |
| Kết nối valid rồi ghi PASS vận hành | Không phát hiện object thiếu quyền, sai khóa hoặc cập nhật bị mất | Lưu bằng chứng cho từng cổng, thử S0/S1 và phạm vi quyền |
| Gọi nguồn “không được hỗ trợ” vì full chậm | Gây hiểu sai khả năng sản phẩm và làm mất ứng viên hữu ích | Giữ trạng thái hỗ trợ; ghi NOT_FIT cho SLA của yêu cầu này |
| Dùng object gross thay net signed | Số liệu sai dù luồng chạy không lỗi | Mapping lại từ hợp đồng chỉ tiêu, giữ test chứng từ và số âm |
| Cộng mọi bản ảnh delta như giao dịch mới | Tiền tăng thêm khi chỉ đổi thuộc tính | Xác minh operation/image và cơ chế áp dụng thay đổi theo khóa |
| Bỏ mã hệ thống trong khóa | Hai nguồn có cùng số chứng từ bị gộp/đè | Thiết kế khóa canonical từ khóa nguồn đầy đủ và SourceSystemID |
| Coi quyền nguồn tự truyền nguyên vẹn sang kho | Tổng, chi tiết hoặc export lộ phạm vi ngoài quyền | Ghi và thử mô hình quyền đích bằng danh tính tiêu thụ phù hợp |
| Xem data product như tên khác của bảng | Thiếu dữ kiện về hạt, độ mới và điều kiện tiêu thụ | Lập tuyến sản phẩm riêng, xác minh catalog/activation/access và nguồn gốc |
| Không kiểm chứng lại sau nâng cấp | Quyết định cũ bị dùng cho môi trường đã đổi | Gắn tác nhân review, giữ phiên bản và chạy lại phần bị ảnh hưởng |

## Bài thực hành

Các bài độc lập nếu không nói khác. Tất cả quan sát là giả lập; không cần truy cập hoặc thay đổi một SAP tenant thật.

### Bài 1 — Phân loại ba trục thay vì một ô Supported

Cho ba ứng viên của R1:

- A: tài liệu đúng tổ hợp, thử full đúng tiền/khóa, mất ít nhất 18 phút; chưa có delta đã xác minh.
- B: chỉ có tên CDS trong danh sách query, không có bằng chứng cho đường extraction đề xuất.
- C: đường ODP được hỗ trợ, lấy đủ dòng nhưng dùng gross 12800000 VND thay net signed 12000000 VND.

Hãy điền `support_evidence`, `verification`, `fitness`, `decision`. Với mỗi mục, viết một việc cụ thể cần làm nếu muốn xem lại quyết định. Không diễn giải “chưa có bằng chứng” thành “SAP không bao giờ hỗ trợ”.

### Bài 2 — Đổi consumer có cần mục mới không?

C05 của PRV-B đã đạt cho BW/4HANA qua ODP. Nhóm khác muốn dùng cùng object vào Datasphere qua một tính năng khác và đề nghị sao chép nguyên trạng thái PASS. Hãy nêu các trường phải khác, các bằng chứng nào có thể tham chiếu lại và các bằng chứng nào phải kiểm chứng riêng. Viết điều kiện chặn triển khai khi chưa đủ hồ sơ.

### Bài 3 — Đọc kết quả S1 bị nhân bản

Đường PUB-A tại S1 có đủ P01–P04, nhưng P03 xuất hiện hai dòng 300 EUR do nhận bản ảnh đổi nhóm. Tổng hiển thị là 1550 EUR. Hai nguồn còn lại đúng 750 USD và 12500000 VND.

1. Tính kết quả PUB-A đúng và chênh lệch.
2. Nêu số khóa duy nhất và số dòng vật lý sai nếu chỉ có lỗi này.
3. Giải thích vì sao không thể bù -300 EUR ở nguồn.
4. Viết một ca Given–When–Then cho việc thử lại, có cả nhóm C và quyền U_PUB.

### Bài 4 — Bằng chứng cũ sau nâng cấp

OP-C vừa nâng cấp; C10 có report thử số tiền đúng từ trước nâng cấp. Chưa kiểm tra object lifecycle, prerequisites hoặc thay đổi consumer. Người dùng vẫn cần R1, nhưng không có chỉ thị cho phép bỏ qua các cổng.

Hãy viết trạng thái tạm thời và danh sách tối thiểu cần kiểm chứng lại. Phân biệt “số cũ tính đúng” với “tuyến hiện tại đủ điều kiện chạy”. Không đề xuất mở quyền toàn hệ thống để kiểm tra nhanh.

### Bài 5 — Data product mới có tên gần chỉ tiêu

Một mục catalog BDC có nhãn “Revenue”, nhưng chưa rõ có hạt hóa đơn hay chỉ tổng theo tháng, chưa biết gói đã kích hoạt chưa và chưa có quyền tiêu thụ được xác minh. Có thể thay C01/C05/C10 ngay không? Hãy tạo năm câu hỏi dữ kiện cần trả lời, xác định trạng thái danh mục và nêu điều kiện để chuyển sang phép thử đối chiếu.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho năm bài thực hành</summary>

**Bài 1.** A: hỗ trợ MATCHED cho chế độ full, phép thử full PASS, fitness NOT_FIT, quyết định REJECT_FOR_SCOPE của R1. Có thể xem lại khi có đường cập nhật được hỗ trợ và chứng minh độ mới; không chỉ đổi lịch chạy. B: UNVERIFIED, NOT_RUN hoặc BLOCKED theo hồ sơ, UNDECIDED, HOLD; cần xác minh đúng capability và đường consumer trước thử. C: MATCHED cho đường ODP, kiểm chứng nghiệp vụ FAIL, NOT_FIT, REJECT_FOR_SCOPE; cần xác minh measure net signed, mapping và chạy lại chứng từ/số âm. Không sửa hồ sơ hỗ trợ sản phẩm để giải thích lỗi chọn measure.

**Bài 2.** Tạo mục tuyến mới hoặc phiên bản tách biệt. Thay consumer, feature, protocol/service/provider liên quan, load contract, target object, quyền đích và bằng chứng thử. Có thể tham chiếu hồ sơ môi trường nguồn và mô tả nghiệp vụ nếu còn cùng phiên bản/phạm vi, nhưng không sao chép kết quả kết nối, delta, hiệu năng và bảo mật của đường BW sang đường Datasphere. Khi một điều kiện hỗ trợ hoặc phép thử bắt buộc chưa có, giữ HOLD; không phát hành tuyến mới như đã đạt R1.

**Bài 3.** Đúng là 1250 EUR; sai lệch `1550 - 1250 = +300 EUR`. Có 4 khóa duy nhất nhưng 5 dòng vật lý trong trạng thái cuối bị lỗi. P03 chỉ đổi nhóm, không sinh thêm tiền; tạo bù -300 sẽ làm sai nghiệp vụ và che lỗi áp dụng thay đổi. Ca mẫu: Given S0 và thay đổi P04/P03 của S1, When áp dụng cập nhật theo contract rồi U_PUB đọc báo cáo/export, Then chỉ P01–P04, 4 dòng và 4 khóa, tổng 1250 EUR, nhóm A 800 EUR, nhóm C 450 EUR, không có khóa PRV-B/OP-C. Bằng chứng phải cho thấy P03 có đúng trạng thái nhóm C.

**Bài 4.** Đánh dấu cần kiểm chứng lại/HOLD trong phạm vi bị ảnh hưởng, giữ lịch sử report cũ. Xác minh release hiện tại, tài liệu hỗ trợ và lifecycle object, prerequisites/notes áp dụng, mapping/key/semantics, quyền, kết nối/consumer và các ca initial/cập nhật/độ mới chịu tác động. Tận dụng kiểm thử hồi quy đã có nhưng không dùng ngày kiểm thử cũ như bằng chứng cho một cấu hình mới. Phạm vi đọc và danh tính kiểm thử vẫn theo phê duyệt.

**Bài 5.** Chưa được thay ngay. Năm câu hỏi: (1) Product/package ID, phiên bản và nguồn/edition nào? (2) Hạt/khóa và measure có đúng net signed cùng đơn vị/vai trò ngày không? (3) Có đủ lịch sử, loại thay đổi và độ mới R1 không? (4) Điều kiện formation/kích hoạt/sẵn có đã đạt chưa? (5) Ai được tiêu thụ và quyền tổng/chi tiết/export ở đích thế nào? Giữ HOLD/UNDECIDED; chỉ chuyển sang thử khi có tuyến được hỗ trợ, điều kiện truy cập đáp ứng và dữ kiện đủ để tái hiện S0/S1 hoặc fixture tương đương. Không suy khả năng từ nhãn Revenue.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “tên CDS + Supported=Yes” không đủ để làm danh mục triển khai?
2. Một nguồn có tài liệu hỗ trợ nhưng không đạt 15 phút có phải là nguồn không được SAP hỗ trợ không?
3. Bằng chứng ODP vào BW/4HANA có tự áp dụng cho Datasphere không?
4. Khi nào cần tách mục cho ABAP SQL service với mục CDS extraction?
5. Tại sao tổng đúng chưa đủ chứng minh delta và quyền đúng?
6. Một nguồn hoặc data product đổi phiên bản cần giữ lại điều gì trong hồ sơ?

<details>
<summary>Mở gợi ý tự kiểm tra</summary>

1. Thiếu edition/release, hệ thống, consumer/feature, load contract, ngữ nghĩa, quyền và bằng chứng vận hành. Cùng tên có thể tương ứng nhiều quyết định.
2. Không. Phải tách hỗ trợ sản phẩm, kết quả kiểm thử và mức phù hợp cho yêu cầu. C07 là ví dụ nguồn full đọc đúng nhưng không đạt R1.
3. Không. Chỉ những bằng chứng còn cùng phạm vi mới có thể tham chiếu lại; đường truy cập và consumer mới cần điều kiện hỗ trợ và phép thử riêng.
4. Khi đó là hai đường đọc khác nhau dù xuất phát từ dữ liệu liên quan. Không đồng nhất service publication, capability, provider/container hoặc cơ chế cập nhật.
5. Có thể mất/nhân dòng, dùng after-image sai, lộ dữ liệu ngoài quyền hoặc có sai lệch triệt tiêu. Cần kiểm tập khóa, trạng thái dòng, ngữ cảnh và truy cập thực tế.
6. Giữ phiên bản cũ và bằng chứng cũ để truy vết, đồng thời đánh dấu phạm vi cần review; cập nhật release/object/route và chạy lại các cổng bị ảnh hưởng trước khi tiếp tục khẳng định đạt.

</details>

## Checklist nghiệm thu danh mục

- [ ] Mỗi hệ thống được nhận diện đúng edition, release và client/tenant.
- [ ] Mỗi mục gắn với yêu cầu nghiệp vụ và phạm vi dữ liệu rõ ràng.
- [ ] Nguồn và consumer được nối bằng một đường đọc cụ thể, không chỉ tên connector.
- [ ] Tài liệu hỗ trợ khớp phiên bản/tính năng; tài liệu latest không được dùng mù quáng.
- [ ] Object có capability và tình trạng phát hành phù hợp cho đường đó.
- [ ] Full/delta và loại thay đổi được ghi theo bằng chứng, không suy từ tên gọi.
- [ ] Điều kiện chưa đạt có trạng thái, chủ xử lý và ảnh hưởng quyết định.
- [ ] Hạt, khóa nguồn/canonical, tiền/đơn vị và vai trò ngày có thể đối chiếu.
- [ ] Phép thử có số dòng, tập khóa và tổng theo từng đơn vị, gồm số âm.
- [ ] Cách áp dụng thay đổi không nhân tiền khi chỉ thay thuộc tính.
- [ ] Danh tính nạp và quyền người dùng tiêu thụ được kiểm tra riêng.
- [ ] Không lưu secrets hoặc chia sẻ bằng chứng nhạy cảm sai đối tượng.
- [ ] Mục được chọn có quyết định đúng phạm vi, giới hạn và tác nhân review.
- [ ] Quan sát mô phỏng không bị trình bày như kết quả đã chạy SAP production.

## Tài liệu tham khảo

Các nguồn sau xác minh các phần khả năng sản phẩm khác nhau. Chọn đúng edition, release, consumer và tính năng khi áp dụng. Danh mục trạng thái, fixture, tuyến `EDU_`, số liệu và các quyết định R1 trong bài là thiết kế học tập riêng.

1. [SAP Help — Data Integration, S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html): lớp CDS extraction, release/capability và phân biệt full/delta.
2. [SAP Help — Architecture Overview for Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/36b7901040cb4c18b557ca9cc90a7002.html): consumer, communication scenario và đường tích hợp của Public Edition.
3. [SAP Help — SAP S/4HANA Cloud Connections, Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a98e5ffdf47c44d9a845dca01a18bd82.html): khả năng theo feature, CDS extraction, ABAP SQL service và lựa chọn legacy; đối chiếu phiên bản hiện dùng.
4. [SAP Help — SAP S/4HANA On-Premise Connections, Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html): phân loại nguồn và cách sử dụng kết nối on-premise.
5. [SAP Help — SAP S/4HANA and Other ABAP Sources for Replication Flows](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/3f70579c92434f4f88471bba2bd70893.html): release/security notes và prerequisites theo nguồn.
6. [SAP Help — Extracting and Replicating Data with Operational Data Provisioning Framework](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/202710d1cee84333a4f4d593324bdf51.html): vai trò ODP và các loại provider trong acquisition của BW/4HANA.
7. [SAP Help — CDS Views for Data Extraction, S/4HANA and Private Edition 2023 FPS02](https://help.sap.com/docs/PRODUCTS/f5d3e1005efd4e86acf9a65abf428082/26091435737c4a62b8e0695846f5ff8d.html?locale=en-US&version=2023.002): ví dụ khả năng extraction được phát hành theo release; không phải ma trận chung cho mọi nghiệp vụ.
8. [SAP Help — ABAP CDS Reader, Data Intelligence](https://help.sap.com/docs/r/97fce0b6d93e490fadec7e7021e9016e/Cloud/en-US/df331fcbeea244f887bb2ab90378e277.html): ngữ cảnh khám phá khả năng initial/delta và `I_DataExtractionEnabledView`; không dùng để thay điều kiện của consumer khác.
9. [SAP Help — Catalog Concepts, SAP Business Data Cloud](https://help.sap.com/docs/business-data-cloud/governing-and-publishing-data-in-catalog/catalog-concepts): data product, catalog và quyền/điều kiện tiêu thụ.
