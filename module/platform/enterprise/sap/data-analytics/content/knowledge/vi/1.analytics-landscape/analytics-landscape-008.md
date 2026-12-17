# Lập ma trận tính năng theo phiên bản, edition và giấy phép

> Một tính năng xuất hiện trong tài liệu SAP chưa chứng minh rằng doanh nghiệp được phép và đã sẵn sàng sử dụng tính năng đó trên hệ thống đang có. Ma trận tốt phải nối từng hành vi cần bàn giao với đúng edition, phiên bản, kiểu kết nối, khu vực triển khai, quyền sử dụng và bằng chứng kiểm thử; ô chưa có bằng chứng phải được giữ là chưa xác minh, không tô xanh theo tên sản phẩm.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Tách một yêu cầu như “làm báo cáo và forecast trong SAC” thành các hành vi có thể kiểm tra độc lập.
- Phân biệt khả năng được hỗ trợ, quyền sử dụng theo hợp đồng, cấu hình đã bật và quyền của người dùng cụ thể.
- Lập ma trận có điều kiện theo SAP S/4HANA, Datasphere, BW/4HANA, Business Data Cloud và SAP Analytics Cloud mà không trộn edition hay phiên bản tài liệu.
- Xác định bằng chứng còn thiếu, người xác nhận và ảnh hưởng của khoảng trống đó đến phương án bàn giao.
- Thiết kế ca thử khẳng định và ca thử từ chối để không nhầm thao tác của quản trị viên với khả năng của người dùng nghiệp vụ.

Sản phẩm của bài là **một ma trận quyết định kèm hồ sơ bằng chứng**, không phải một danh sách tính năng marketing. Bài không thay người phụ trách hợp đồng diễn giải quyền thương mại và không thay kiểm thử trên landscape đích.

## 1. Vì sao một cột “Có/Không” dễ dẫn đến cam kết sai?

Xét phát biểu: “SAP Analytics Cloud có planning, vì vậy mọi người đang xem story đều nhập và công bố forecast được”. Phát biểu này bỏ qua ít nhất ba câu hỏi:

1. Hành vi cần làm là xem actual, nhập một ô, tạo model, tạo phiên bản hay publish phiên bản?
2. Người thực hiện có loại giấy phép và quyền tương ứng với đúng hành vi đó không?
3. Model, kết nối và thiết lập đang sử dụng có phù hợp với hành vi cần làm không?

Tài liệu SAP phân biệt **license**, **role** và **permission**. License giới hạn tập khả năng của người dùng; role gom các permission; permission cho phép tác vụ hay truy cập đối tượng cụ thể. Không dùng việc thấy một nút hoặc chạy bằng tài khoản chủ hệ thống để suy ra mọi người dùng đều có quyền như nhau. [Nguồn SAP về license, role và permission](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/72ae65446c7943be80905c1d83a57a4a.html).

Một ô “Không” cũng có thể sai. Không thấy menu có thể do role, đối tượng chưa được chia sẻ, cấu hình chưa xong hoặc tài liệu chưa được tra đúng. Đó không tự động là bằng chứng rằng phiên bản sản phẩm không hỗ trợ.

| Phát biểu nhìn có vẻ đủ | Điều thực sự đã biết | Điều chưa được phép kết luận |
|---|---|---|
| Tài liệu có chức năng X | Có một mô tả chức năng trong ngữ cảnh tài liệu đó | X được hỗ trợ trên đúng edition, bản phát hành và kiểu model đang dùng |
| Tenant hiển thị nút X | Một tài khoản thấy điều khiển | Hợp đồng cho phép dùng X trong production và mọi người dùng làm được |
| Admin chạy X thành công | Một tác vụ kỹ thuật đã chạy trong phạm vi admin | Người lập kế hoạch được phép thao tác; dữ liệu và quyền đều đúng |
| Có SAP Business Data Cloud | Có một gói/landscape mang tên đó | Mọi thành phần và tính năng đều sẵn tại region của doanh nghiệp |
| Kết nối source thành công | Có một đường kết nối hoạt động | Nguồn cụ thể hỗ trợ initial, delta, xóa và replay theo yêu cầu |

**Nguyên tắc:** tên sản phẩm là điểm bắt đầu tra cứu, không phải đơn vị nghiệm thu.

## 2. Bảy trục phải được tách trong ma trận

### 2.1. Hành vi nghiệp vụ và đối tượng dữ liệu

Viết một động từ và một đối tượng rõ ràng cho mỗi dòng. Ví dụ:

- Đọc doanh thu actual theo công ty từ model đã công bố.
- Nhập forecast vào phiên bản làm việc của planning model.
- Công bố phiên bản forecast sau khi kiểm tra phạm vi dữ liệu.
- Tạo hoặc sửa cấu trúc planning model.
- Nạp lần đầu một CDS extractor đã được xác định.
- Nạp các thay đổi của chính extractor đó theo cơ chế delta được hỗ trợ.

Không gộp “xem và nhập và tạo model” vào một dòng. Nếu xem được nhưng tạo model bị chặn, một trạng thái duy nhất không mô tả được kết quả.

Ghi luôn cấp chi tiết cần bàn giao: một dòng chứng từ, một dòng kế hoạch theo tháng/công ty/sản phẩm hay một số tổng hợp. Một tính năng biểu đồ có thể hiển thị số nhưng chưa đáp ứng yêu cầu truy ngược chứng từ hoặc nhập ở grain mong muốn.

### 2.2. Sản phẩm, edition và cách triển khai

Phải ghi đầy đủ ngữ cảnh nguồn và đích. “S/4HANA” không đủ để tra một chức năng kết nối. Cần phân biệt SAP S/4HANA Cloud Public Edition, Private Edition và hệ thống on-premise; tiếp tục xác minh cách kết nối được hỗ trợ cho đúng cặp nguồn–đích.

Tương tự, không suy một quy trình áp dụng cho Datasphere trong mọi cách cấp tenant. Với BW/4HANA, ghi đúng release và các thành phần liên quan đến luồng dữ liệu đang đánh giá; không chỉ ghi “BW mới”.

Một mẫu định danh tối thiểu:

```text
Mã landscape / môi trường:
Nguồn: sản phẩm + edition + release/support level liên quan
Đích: sản phẩm + release hoặc mốc kiểm tra cloud
Kiểu tenant / cách cung cấp dịch vụ:
Đường kết nối và đối tượng nguồn:
Phạm vi sử dụng: thử nghiệm hay production
Region / data center / hyperscaler liên quan:
Người xác nhận baseline và ngày xác nhận:
```

Không ghi host, mật khẩu, token hoặc nội dung hợp đồng nhạy cảm vào tài liệu đào tạo hay bảng chia sẻ rộng. Ma trận dự án có thể tham chiếu đến mã bằng chứng trong nơi lưu trữ được kiểm soát.

### 2.3. Phiên bản và thời điểm có hiệu lực của thông tin

Hai con số phải tách biệt:

- **Phiên bản của hệ thống được đánh giá.** Lấy từ bằng chứng quản trị, không đoán qua giao diện.
- **Phiên bản hoặc ngày kiểm tra tài liệu.** Có thể là nhánh release cụ thể hoặc tài liệu cloud hiện hành tại thời điểm tra cứu.

Bài học này dùng tên trang SAP làm nguồn tra cứu, không cung cấp bảng khả năng bất biến cho mọi release. Các tài liệu SAP có thể đổi theo nhánh phiên bản. Khi dùng đường dẫn `release` hoặc `LATEST`, người lập ma trận vẫn phải lưu nhãn phiên bản hiển thị và ngày đã đối chiếu.

Nếu hệ thống chưa nâng cấp, tính năng được mô tả ở tài liệu mới hơn không phải là tính năng của hệ thống hiện tại. Nếu đã nâng cấp, phép thử cũ chưa chứng minh chức năng vẫn đáp ứng sau thay đổi. Tương tự, một ghi chú roadmap chỉ là đầu vào theo dõi; chưa phải bằng chứng dùng để cam kết bàn giao.

### 2.4. Kết nối, model và chế độ tải

Cùng một nguồn có thể có nhiều đường truy cập. Phải ghi tên connection type, loại đối tượng và thao tác: federation qua remote table, replication, data flow hay replication flow, tùy đúng ngữ cảnh được tài liệu hỗ trợ.

SAP có bảng riêng về **Features Supported by Connections** trong Datasphere. Vì vậy, dòng “kết nối S/4HANA” cần được phân rã theo chức năng và điều kiện kết nối, không sao chép nguyên kết luận từ một loại nguồn khác. Một initial load thành công chưa chứng minh delta load được hỗ trợ hoặc đã cấu hình đúng. [Bảng tính năng theo connection của SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US).

Riêng CDS, một view phục vụ phân tích không vì thế tự động là extractor phù hợp. Tài liệu Data Integration của S/4HANA Cloud Public Edition nêu đường trích xuất dựa trên CDS được bật cho extraction. Với từng đối tượng, phải xác minh tiếp phạm vi sử dụng và cơ chế nạp được hỗ trợ. [Nguồn SAP về Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html).

Đối với SAC, tách hành vi đọc dữ liệu qua kết nối đang có khỏi hành vi nhập và công bố kế hoạch. Không suy “live” đồng nghĩa “ghi trở lại mọi nguồn”. Dòng ma trận cần chỉ rõ dữ liệu được đọc từ đâu, nơi lưu kế hoạch và đường cập nhật được thiết kế.

### 2.5. Region, thành phần và điều kiện cung cấp

Region không phải một ghi chú địa lý tùy chọn. Một thành phần có thể có mặt ở region này nhưng chưa có ở region khác; ngay trong một thành phần, tính năng cụ thể có thể còn giới hạn.

SAP công bố bảng data center availability cho Business Data Cloud theo thành phần, kèm trường hợp cần đọc giới hạn chi tiết. Bằng chứng “BDC có ở region R” không thay được bằng chứng “thành phần C và tính năng F được cung cấp ở region R”. [Bảng availability chính thức của SAP](https://help.sap.com/docs/business-data-cloud/product-availability-information/data-center-availability-in-sap-business-data-cloud).

Trong ma trận, giữ ba trường tách biệt:

- Thành phần đã có trong vùng triển khai được chọn chưa?
- Tính năng đang xét có điều kiện hay giới hạn riêng tại đó không?
- Tenant của doanh nghiệp đã được provision/configure theo điều kiện đó chưa?

Đổi region là một thay đổi kiến trúc, không phải thao tác sửa ô để biến đỏ thành xanh. Nó có thể tác động đến vị trí dữ liệu, kết nối, độ trễ và vận hành; cần người có trách nhiệm phê duyệt phương án riêng.

### 2.6. Quyền sử dụng, loại giấy phép và phạm vi hợp đồng

Ghi “đã mua SAC” chưa đủ. Cần liên kết tác vụ với loại quyền sử dụng, nhóm người dùng và điều kiện được người phụ trách thương mại xác nhận. Không suy điều khoản của một khách hàng từ tài liệu sản phẩm công khai.

Với planning, SAP có bảng tính năng theo license type. Việc xem planning content hoặc mô phỏng trong một phạm vi cho phép không được đánh đồng với toàn bộ quyền tạo model, nhập và publish kế hoạch dùng chung. Phải kiểm tra đúng **hành vi**, loại model và chú thích của bảng, thay vì dùng một nhãn chung “planning: có”. [Bảng SAP về tính năng cho planning model](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/release/en-US/20d92cebb9f94699949f99bd54a169bd.html).

Bằng chứng thương mại cần đủ cho quyết định nhưng không phát tán nguyên hợp đồng: mã điều khoản hoặc mã xác nhận nội bộ, phạm vi đã xác nhận, người xác nhận, ngày và giới hạn. Nếu chưa có xác nhận, trạng thái là **CHƯA_XÁC_MINH_QUYỀN_SỬ_DỤNG**, không phải “được dùng vì demo chạy”.

### 2.7. Cấu hình, role và chất lượng vận hành

Sau khi hỗ trợ kỹ thuật và quyền sử dụng đã rõ, vẫn phải kiểm tra:

- Đối tượng, kết nối và phụ thuộc đã được cấu hình chưa?
- Người dùng nghiệp vụ có role và quyền dữ liệu đúng phạm vi không?
- Thao tác có tạo ra số liệu đúng và dấu vết cần thiết không?
- Độ trễ và thời gian phản hồi có đạt mức đã thỏa thuận không?
- Có xử lý được lỗi, chạy lại và thay đổi trạng thái dữ liệu không?

Cấu hình là trạng thái môi trường, không phải quyền thương mại. Cấp thêm role cũng không tạo ra một chức năng chưa được phiên bản hỗ trợ. Ngược lại, khi một người dùng bị từ chối đúng thiết kế, không đánh dấu chức năng hỏng chỉ vì ca thử đó không thành công.

## 3. Cấu trúc ma trận có thể dùng để ra quyết định

Không nhất thiết dồn tất cả vào một bảng ngang rất rộng. Có thể dùng bảng quyết định ngắn để xem trạng thái và một phiếu chi tiết cho từng dòng.

### 3.1. Bảng quyết định

| Trường | Cách ghi hữu ích |
|---|---|
| Mã yêu cầu | Một mã ổn định cho một hành vi, ví dụ F-02 |
| Hành vi / kết quả | “Người lập kế hoạch công ty A publish forecast tháng 12”, không chỉ “Planning” |
| Baseline | Mã tham chiếu đến đúng edition/release/tenant/region/connection đã chốt |
| Hỗ trợ kỹ thuật | Có, không hoặc chưa xác minh; kèm điều kiện và nguồn |
| Quyền sử dụng | Đã xác nhận, không được phép hoặc chưa xác nhận |
| Cấu hình và quyền | Đã sẵn sàng hoặc thiếu hạng mục cụ thể |
| Bằng chứng thử | Mã ca thử, người dùng, phạm vi dữ liệu và kết quả thực tế |
| Kết luận bàn giao | Đạt, có điều kiện, chưa đủ bằng chứng, không phù hợp hoặc ngoài phạm vi |
| Việc còn thiếu | Hành động, chủ sở hữu và mốc cần giải quyết |

Bảng không nên chỉ đính một URL ở cuối trang. Mỗi điều kiện quan trọng phải nối được với đúng nguồn hay bằng chứng nội bộ của dòng đó.

### 3.2. Phiếu chi tiết của một dòng

Ví dụ dưới đây là **mẫu hồ sơ dự án giả lập**, không phải tên tính năng, mã SKU hay điều khoản thương mại của SAP:

```yaml
requirementId: F-02
behavior: Nhập và công bố forecast theo tháng và công ty
baselineId: BL-01
actorGroup: PLANNER_A
object: Planning model và public version đã được chuẩn bị cho ca thử
sourceOfActuals: Tập actual đã đối soát từ chứng từ nguồn
planStorage: Theo thiết kế planning model của phương án thử
technicalSupport:
  state: VERIFIED_FOR_BASELINE
  evidence: DOC-02
commercialUse:
  state: CONFIRMED_IN_EXAMPLE
  evidence: ENT-01
configuration:
  state: READY_IN_EXAMPLE
  evidence: CFG-02
permissions:
  state: TESTED_FOR_NAMED_ROLE
  evidence: SEC-02
acceptanceTest: T-02
result: ACCEPTED_FOR_DEFINED_SCOPE
limitations:
  - Không bao gồm tạo hoặc thay đổi cấu trúc model
  - Không bao gồm ghi forecast trở lại chứng từ SAP S/4HANA
reviewTriggers:
  - Đổi phiên bản hoặc kiểu model
  - Đổi quyền sử dụng hoặc role của nhóm người dùng
  - Đổi đường kết nối hay nơi lưu kế hoạch
```

Một thiết kế thật thay các nhãn bằng định danh và bằng chứng có thật. `CONFIRMED_IN_EXAMPLE` chỉ có nghĩa là dữ kiện đề bài giả định đã được cung cấp; tuyệt đối không dùng nhãn đó để xác nhận hợp đồng thật.

### 3.3. Quy tắc kết luận theo các cổng độc lập

```mermaid
flowchart TD
    A["Hành vi và baseline đã rõ"] --> B{"Hỗ trợ kỹ thuật đúng điều kiện?"}
    B -->|"Không"| C["Loại phương án hoặc đổi thiết kế"]
    B -->|"Chưa rõ"| D["Giữ chưa đủ bằng chứng"]
    B -->|"Có"| E{"Quyền sử dụng đã xác nhận?"}
    E -->|"Chưa"| D
    E -->|"Không được phép"| C
    E -->|"Có"| F{"Region và cấu hình đáp ứng?"}
    F -->|"Chưa"| G["Ghi điều kiện và người xử lý"]
    F -->|"Có"| H["Thử vai trò nghiệp vụ và ca từ chối"]
    H --> I{"Số liệu và phạm vi quyền đúng?"}
    I -->|"Không"| G
    I -->|"Có"| J["Chấp nhận đúng phạm vi và lưu bằng chứng"]
```

Đây là luồng ra quyết định cho hồ sơ, không phải luồng provisioning của SAP. Không cho phép bù trừ giữa các cổng: một ca thử nhanh không bù cho quyền sử dụng chưa rõ; hợp đồng đầy đủ không bù cho kết quả tính sai.

## 4. Sản phẩm mẫu: chốt phạm vi actual và forecast mà không cam kết quá mức

### 4.1. Bối cảnh và dữ kiện

Doanh nghiệp giả lập muốn bàn giao:

- Báo cáo doanh thu actual tháng 11 theo công ty.
- Nhập và công bố forecast tháng 12 cho công ty A.
- Đánh giá khả năng tự động nạp thay đổi và một thành phần bổ sung trong BDC.

Baseline giả lập BL-01 ghi nguồn là SAP S/4HANA Cloud Public Edition 2602 và SAC ở nhánh tài liệu Q4 2026 (2026.21). Đây là các nhãn dùng để minh họa cách chốt baseline; **không phải khẳng định một kết hợp cụ thể đã được SAP hoặc khách hàng chứng nhận**. Datasphere là dịch vụ cloud được nhóm dự án kiểm tra tại mốc ghi trong BL-01; region giả lập được ký hiệu R-1, không ánh xạ tới một data center thật.

Đề bài cung cấp các bằng chứng sau:

- DOC-01: tài liệu đúng baseline đã được người kỹ thuật đối chiếu cho hành vi đọc model được chọn.
- DOC-02: bảng tác vụ planning đã được đối chiếu cho hành vi nhập và publish của nhóm PLANNER_A.
- ENT-01: người phụ trách hợp đồng xác nhận phạm vi dùng production của các nhóm cho F-01 và F-02. Đề bài không cung cấp quyền tạo model mới.
- CFG-01/02: model báo cáo và planning model được chuẩn bị; người dùng VIEW_A chỉ có phạm vi đọc công ty A, PLANNER_A có quyền làm việc ở forecast công ty A.
- DELTA-01: chỉ có biên bản initial load; chưa có bằng chứng delta của extractor và đường kết nối cụ thể.
- REGION-01: mới có bằng chứng BDC cockpit được cung cấp tại R-1, chưa có bằng chứng cho thành phần bổ sung C-EXT. C-EXT là nhãn giả lập của yêu cầu, không phải tên sản phẩm SAP.

Dữ liệu actual giả lập, đơn vị triệu VND:

| Dòng nguồn | Công ty | Kỳ | Loại | Số tiền có dấu |
|---|---|---|---|---:|
| A-01 | A | Tháng 11 | Hóa đơn | 100 |
| A-02 | A | Tháng 11 | Hóa đơn | 50 |
| A-03 | A | Tháng 11 | Điều chỉnh giảm | -20 |
| B-01 | B | Tháng 11 | Hóa đơn | 80 |

Actual A = 100 + 50 − 20 = **130**; actual B = **80**; tổng toàn phạm vi = **210**. Budget tháng 12 của A là **140**. Nhóm PLANNER_A cần công bố forecast **145**, tức cao hơn budget **5** triệu. Đây là so sánh hai phiên bản của tháng 12; không dùng actual tháng 11 làm budget hoặc cộng actual vào forecast.

### 4.2. Ma trận đã lập từ dữ kiện

| Mã | Hành vi | Hỗ trợ / quyền sử dụng | Bằng chứng thử giả lập | Kết luận phạm vi |
|---|---|---|---|---|
| F-01 | VIEW_A xem actual tháng 11 của A | DOC-01, ENT-01; CFG-01 | T-01 thấy 3 dòng A, tổng 130; không thấy B | Đạt trong phạm vi đọc A |
| F-02 | PLANNER_A nhập và publish forecast tháng 12 A | DOC-02, ENT-01; CFG-02 | T-02 công bố 145; budget vẫn 140; VIEW_A không được sửa | Đạt cho tác vụ và phiên bản đã định |
| F-03 | Nạp delta tự động cho đối tượng nguồn đã chọn | Có initial load, thiếu xác nhận mode delta và phép thử | Chưa có T-03 hợp lệ | Chưa đủ bằng chứng; không cam kết lịch delta |
| F-04 | Dùng thành phần C-EXT ở R-1 | Có cockpit, chưa đủ chứng cứ thành phần và quyền dùng C-EXT | Chưa có | Chưa đủ bằng chứng; ngoài đợt bàn giao hiện tại |
| F-05 | PLANNER_A tạo mới cấu trúc planning model | Chưa có xác nhận kỹ thuật/quyền dùng cho hành vi này | Không nằm trong T-02 | Không thuộc phạm vi đã nghiệm thu |

“Đạt” ở đây là kết quả của **hồ sơ và ca thử giả lập trong đề**, không phải kết quả thử trên tenant thật. Khi triển khai, các ô T-01/T-02 phải thay bằng biên bản thực tế, có ngày, tài khoản thử và phiên bản đối tượng.

### 4.3. Bộ kết quả nghiệm thu đầy đủ

| Ca thử | Đầu vào / vai trò | Kết quả kỳ vọng và bằng chứng cần lưu |
|---|---|---|
| T-01a | VIEW_A, công ty A, tháng 11 | Actual = 130; drill/detail có A-01, A-02, A-03 đúng dấu; không xuất hiện B-01 |
| T-01b | Người quản lý được cấp phạm vi A và B | A = 130, B = 80, tổng = 210; tổng khớp các dòng đã cho |
| T-02a | PLANNER_A nhập forecast A tháng 12 = 145 | Giá trị được lưu/công bố ở đúng forecast và phạm vi; budget 140 không thay đổi; chênh = 5 |
| T-02b | VIEW_A thử sửa forecast | Bị từ chối theo thiết kế; giá trị đã công bố vẫn 145 |
| T-02c | PLANNER_A yêu cầu sửa forecast B | Bị từ chối; dữ liệu B không bị ghi sai phạm vi |
| T-02d | So sánh nguồn sau publish | Không có chứng từ S/4HANA bị thay đổi do thao tác publish forecast theo thiết kế của case |

Một kiểm thử dương tính “publish thành công” chưa đủ. Hai ca từ chối T-02b/c phải chứng minh không phát sinh thay đổi, không chỉ nhìn một thông báo trên màn hình.

### 4.4. Ba điểm phân tích thiết kế

**Tách hành vi để không nâng quyền quá rộng.** F-02 chỉ nghiệm thu nhập/publish vào model đã chuẩn bị. Nó không kéo theo F-05 tạo model. Nếu gộp hai hành vi, nhóm có thể đề nghị quyền rộng hơn nhiệm vụ mà vẫn không biết cần thêm loại quyền sử dụng nào.

**Tách chỉ tiêu khỏi nút bấm.** T-01 không chỉ kiểm tra story mở được; nó đối chiếu 130 với ba dòng A, giữ dòng −20 và kiểm tra B không lọt vào phạm vi. Nếu chỉ chụp tổng 210 bằng admin, không chứng minh VIEW_A dùng được hoặc số A đúng.

**Tách chứng cứ đường nạp khỏi chứng cứ nội dung báo cáo.** Actual được đối chiếu sau initial load không chứng minh khả năng delta và replay. F-03 cần hồ sơ khác: đúng extractor, mode được hỗ trợ, thay đổi nguồn có kiểm soát, kết quả ở đích và xử lý chạy lại.

### 4.5. Ngoại lệ: sau thay đổi role, người dùng mất quyền publish

Giả sử F-02 từng qua T-02a nhưng một đợt thay đổi role khiến PLANNER_A chỉ xem được forecast. Không sửa kết luận thành “SAC không có publish” và không lập tức cấp vai trò admin.

Cách xử lý:

1. Giữ bằng chứng cũ, ghi rõ nó thuộc cấu hình trước thay đổi.
2. So phiên bản role, quyền trên model/version và loại license đang tiêu thụ với baseline đã nghiệm thu; nhờ người quản trị xác minh theo quy trình của tổ chức.
3. Đánh dấu F-02 **cần kiểm tra lại sau thay đổi cấu hình**, tạm không tuyên bố sẵn sàng bàn giao.
4. Khi đã khôi phục cấu hình được phép, chạy lại T-02a, T-02b và T-02c, không chỉ thử tài khoản bị lỗi.
5. Chỉ cập nhật kết luận sau khi giá trị, phạm vi và bằng chứng khớp; không ghi đè mất lịch sử.

Nếu phát hiện quyền sử dụng thực tế chưa được xác nhận, dừng cam kết sử dụng chức năng đó trong production và chuyển người phụ trách hợp đồng xử lý. Một role được cấp lại không giải quyết khoảng trống thương mại.

## 5. Kiểm soát thay đổi và cách bàn giao ma trận

Ma trận cần một chủ sở hữu nghiệp vụ, người xác minh kỹ thuật, người xác nhận quyền sử dụng và người chấp nhận kết quả. Không nhất thiết mỗi vai trò là một người khác nhau, nhưng phải biết ai chịu trách nhiệm cho từng bằng chứng.

Những thay đổi sau làm một dòng cần được xem xét lại:

| Thay đổi | Phần cần rà lại | Không được mặc định |
|---|---|---|
| Nâng release hoặc đổi edition nguồn | Tài liệu, đối tượng nguồn, tương thích kết nối và regression | “Bản mới luôn giữ nguyên hành vi” |
| Đổi connection type hoặc từ initial sang delta | Bảng supported features, mode, cấu hình và ca nạp | “Cùng source nên kết quả giống nhau” |
| Đổi model hoặc chỗ lưu kế hoạch | Hành vi nhập, publish, quyền và nơi cập nhật | “Story vẫn giống nên không cần thử” |
| Đổi region, thành phần hoặc cách cung cấp tenant | Availability, điều kiện cung cấp và kết nối | “Có tên sản phẩm là có mọi thành phần” |
| Thay hợp đồng, quota, nhóm người dùng hoặc role | Quyền sử dụng, quyền tài khoản và phạm vi dữ liệu | “Đã từng dùng được thì mãi được phép” |

Hồ sơ bàn giao ngắn nên có: baseline được chấp nhận, ma trận trạng thái, danh sách bằng chứng, các điều kiện chưa giải quyết, tác động nếu không đạt và người nhận vận hành. Tách dữ kiện xác nhận khỏi đề xuất; không biến mốc dự kiến thành cam kết đã được bên có trách nhiệm chấp thuận.

Tài liệu Feature Scope Description của SAC cũng lưu ý phạm vi tính năng có thể phụ thuộc thỏa thuận license và nền tảng cloud; tham chiếu tích hợp trong tài liệu không bảo đảm mọi chức năng được bao gồm. Đây là lý do giữ bằng chứng kỹ thuật và bằng chứng thương mại thành hai cột riêng. [Feature Scope Description của SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/92a4a76cf6ae454cbf55b73df1cc2f3d/9e6c27e1e0fa49939dbc1f701fbbe455.html).

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi “SAP hỗ trợ” | Không biết edition, nguồn và phiên bản nào làm được | Ghi baseline và dẫn đúng tài liệu cho từng hành vi |
| Coi role là license | Cấp thêm quyền nhưng vẫn chưa xác minh phạm vi được dùng | Tách entitlement, license type và permission; nhờ đúng chủ sở hữu xác nhận |
| Dùng ca thử bằng admin để nghiệm thu nhóm nghiệp vụ | Che mất lỗi giới hạn dữ liệu và thao tác | Thử tài khoản đại diện; bổ sung ca từ chối ngoài phạm vi |
| Initial load thành công nên đánh dấu delta “Có” | Thiếu thay đổi hoặc sai dữ liệu sau lượt đầu | Tách dòng delta; xác minh mode và kiểm thử thay đổi/replay riêng |
| Thấy BDC ở region nên đánh dấu tất cả thành phần | Phương án dựa trên thành phần chưa sẵn | Đối chiếu từng thành phần/tính năng tại region và ghi giới hạn |
| Dùng tài liệu bản mới cho hệ thống chưa nâng cấp | Cam kết tính năng không có trên baseline | Chọn nhánh tài liệu phù hợp; nếu chưa rõ thì giữ chưa xác minh |
| Viết “planning: Có” sau khi chỉ xem được một story | Không biết có nhập, lưu, tạo model hay publish được không | Phân rã hành vi và kiểm tra từng quyền với đúng model/version |
| Xóa ô chưa rõ để bảng trông hoàn chỉnh | Người nhận tưởng không còn điều kiện | Giữ trạng thái chưa đủ bằng chứng, người xử lý và tác động bàn giao |

## Bài thực hành

### Bài 1: Phân rã một yêu cầu

Yêu cầu giả lập: “12 người xem actual, 3 người nhập forecast công ty A, 1 người xây model và tự động lấy thay đổi từ S/4HANA”. Không cung cấp license hoặc cấu hình cụ thể.

Hãy lập ít nhất bốn dòng hành vi. Với mỗi dòng, nêu một bằng chứng kỹ thuật, một bằng chứng quyền sử dụng/quyền người dùng và một ca thử. Không tự chọn gói thương mại hay suy số license cần mua từ số người.

### Bài 2: Kiểm tra ô xanh chưa đủ căn cứ

Một bảng có ba dòng: F-A “xem actual” với bằng chứng admin mở story tổng 210; F-B “publish forecast” với bằng chứng người xem thấy budget 140; F-C “delta” với biên bản initial load thành công. Nhóm nghiệp vụ cần VIEW_A chỉ thấy 130 của A, PLANNER_A công bố forecast 145, nguồn không bị sửa.

Hãy chỉ ra bằng chứng còn thiếu của từng dòng, đổi trạng thái hợp lý và viết kết quả kỳ vọng cho ít nhất một ca từ chối.

### Bài 3: Xử lý điều kiện region

Hồ sơ giả lập cung cấp: cockpit BDC có mặt ở R-1; thành phần X chưa có bằng chứng availability; hợp đồng mới xác nhận quyền dùng thành phần Y; chưa provision X. Nhóm đề nghị đổi dòng X thành “Đạt” vì Y dùng được.

Hãy lập phiếu quyết định cho X gồm ít nhất ba cổng còn thiếu, chủ sở hữu xác minh và điều kiện được đổi kết luận. Không giả định X/Y là thành phần thật của một gói SAP.

### Bài 4: Đánh giá lại sau thay đổi

F-02 của case study đã nghiệm thu forecast A = 145, budget A = 140. Sau thay đổi role, PLANNER_A không publish được; VIEW_A lại nhìn thấy nút nhập nhưng chưa ai thử lưu. Không có thay đổi hợp đồng đã được ghi nhận.

Hãy lập kế hoạch kiểm tra lại theo thứ tự: xác minh baseline, nguyên nhân có thể có, ca thử dương tính/âm tính, bằng chứng dữ liệu và cách cập nhật ma trận. Không đề xuất cấp admin đại trà.

## Câu hỏi tự kiểm tra

1. Vì sao một trang tài liệu mô tả tính năng chưa đủ để xác nhận quyền dùng trong production của một khách hàng?
2. Khác biệt giữa “không hỗ trợ trên baseline” và “chưa đủ bằng chứng” là gì?
3. Khi một kết nối chạy initial load thành công, cần kiểm tra thêm gì trước khi cam kết nạp delta?
4. Vì sao quyền đọc actual, nhập forecast và tạo planning model nên nằm ở các dòng khác nhau?
5. Nếu tổng toàn công ty đúng nhưng VIEW_A thấy dữ liệu B, dòng ma trận có được coi là đạt không? Vì sao?

## Đáp án gợi ý

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

**Bài 1.** Một ma trận bốn dòng đáp ứng yêu cầu có thể như sau. Đây là kế hoạch xác minh, nên cả bốn dòng còn ở trạng thái **chưa đủ bằng chứng**, không phải biên bản đã thử thành công.

| Hành vi | Bằng chứng kỹ thuật cần lấy | Bằng chứng quyền sử dụng và quyền người dùng | Ca thử và đầu ra kỳ vọng |
|---|---|---|---|
| 12 người xem actual | Tài liệu đúng baseline cho story, model và đường đọc nguồn đã chọn | Người phụ trách hợp đồng xác nhận quyền dùng tác vụ đọc; quản trị xác nhận nhóm người xem và phạm vi dữ liệu | Thử tài khoản đại diện trên tập chứng từ đã chốt: tổng và chi tiết khớp nguồn theo từng công ty, ngoài phạm vi bị chặn |
| 3 người nhập/lưu forecast A | Tài liệu đúng loại planning model, phiên bản và hành vi nhập/lưu | Đối chiếu license type cho hành vi đó và quyền model/version; quyền dữ liệu giới hạn ở A | Nhập giá trị thử trong forecast A rồi mở lại phải giữ đúng giá trị; nhập ngoài A bị chặn và không đổi dữ liệu |
| 1 người xây planning model | Tài liệu về tạo/sửa cấu trúc model trên baseline được chọn | Xác nhận quyền dùng cho tác vụ tạo model và permission tương ứng, không suy từ quyền nhập số | Tạo model thử đúng schema đã chốt trong môi trường thử; kiểm tra người chỉ nhập forecast không thể sửa cấu trúc model |
| Tự động lấy thay đổi từ nguồn | Tài liệu extractor, connection type và mode delta đúng đối tượng; điều kiện cấu hình | Xác nhận quyền dùng tích hợp và quyền của tài khoản kỹ thuật trên đúng nguồn/đích | Tạo thay đổi mẫu được kiểm soát, nhận đúng thay đổi ở đích; chạy lại phạm vi thử không nhân đôi, đối chiếu khóa và số tiền |

Nếu nghiệp vụ còn yêu cầu công bố forecast, thêm dòng **publish** cùng bằng chứng license/quyền và ca thử riêng; không tự coi yêu cầu nhập là đã bao gồm publish. Số người chỉ giúp phân vai và chuẩn bị dữ liệu cho đánh giá thương mại, chưa đủ để chọn gói hay kết luận số license phải mua.

**Bài 2.** F-A còn thiếu thử VIEW_A, đối chiếu 130 với ba dòng A và chặn B; admin thấy 210 không chứng minh phạm vi VIEW_A. F-B chưa chứng minh nhập/publish, loại quyền dùng và model phù hợp; thấy budget không phải bằng chứng viết forecast. F-C chỉ chứng minh lượt đầu, phải xác minh mode delta của đối tượng và đường kết nối rồi thử thay đổi/rerun. Đổi các kết luận bàn giao thành chưa đủ bằng chứng cho yêu cầu đang xét. Ca từ chối mẫu: VIEW_A thử sửa forecast 145 phải bị chặn và giá trị vẫn 145; PLANNER_A thử sửa B phải không làm thay đổi B.

**Bài 3.** X thiếu: availability theo thành phần/tính năng ở R-1; quyền sử dụng X; provisioning/cấu hình và quyền người dùng; sau đó còn kiểm thử. Người kiến trúc/kỹ thuật xác minh tài liệu, người phụ trách hợp đồng xác minh entitlement, quản trị tenant xác minh provision/configuration, chủ nghiệp vụ chấp nhận ca thử. Quyền Y không thay cho X. Chỉ đổi sang đạt khi các cổng đều có bằng chứng đúng baseline và kết quả thử đáp ứng yêu cầu; nếu có bằng chứng không hỗ trợ, phải loại phương án hoặc đề xuất phương án khác, không ghi “chưa rõ” mãi.

**Bài 4.** Giữ biên bản cũ và đánh dấu cần kiểm tra sau thay đổi. Đối chiếu role/license đang dùng, quyền model/version/phạm vi, model và release hiện tại với baseline trước. Cần xác minh chứ chưa kết luận nguyên nhân chỉ do role. Thử PLANNER_A nhập/publish 145 ở A; thử VIEW_A lưu phải bị chặn; thử PLANNER_A tác động B phải bị chặn. Đọc lại forecast 145, budget 140, chênh 5 và xác nhận chứng từ nguồn không bị cập nhật theo thiết kế. Cập nhật ma trận bằng bằng chứng mới, người xác nhận và phạm vi đã đạt; không coi nút nhập nhìn thấy là khả năng ghi đã được cho phép.

</details>

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Tài liệu là bằng chứng về phạm vi kỹ thuật trong ngữ cảnh được nêu. Quyền sử dụng thực tế còn phải đối chiếu thỏa thuận, loại license, phạm vi môi trường và đối tượng dùng; không suy từ ví dụ tích hợp.
2. “Không hỗ trợ” cần bằng chứng phủ định cho đúng điều kiện đã chốt; “chưa đủ bằng chứng” là khoảng trống cần làm rõ. Hai trạng thái dẫn tới hành động khác nhau: đổi phương án hoặc tiếp tục xác minh.
3. Cần xác minh nguồn/đối tượng có cơ chế phù hợp, connection và mode hỗ trợ, cấu hình/phụ thuộc, điều kiện xử lý cập nhật/xóa và kết quả thử thay đổi/chạy lại. Không lấy initial làm bằng chứng thay thế.
4. Mỗi hành vi có thể có yêu cầu license, role, đối tượng và kết quả khác nhau. Tách dòng giúp chấp nhận đúng phạm vi và tránh nâng quyền hoặc cam kết vượt nhu cầu.
5. Không. Đúng tổng không bù cho vi phạm phạm vi dữ liệu. Cần vừa đối chiếu số đúng theo từng công ty vừa kiểm chứng quyền của người dùng thực tế, kể cả chi tiết và tổng hợp.

</details>

## Checklist nghiệm thu ma trận

- [ ] Mỗi dòng nêu một hành vi và đầu ra có thể kiểm chứng, không chỉ tên module hay tên sản phẩm.
- [ ] Baseline nguồn và đích ghi rõ edition, release hoặc mốc cloud và môi trường sử dụng.
- [ ] Phiên bản/ngày tra tài liệu được lưu, không lấy tài liệu mới hơn làm chứng cứ cho hệ thống cũ.
- [ ] Connection type, đối tượng, model và mode nạp được xác định đúng cho hành vi.
- [ ] Availability được kiểm tra theo thành phần/tính năng và region, không suy từ cockpit hoặc gói chung.
- [ ] Quyền sử dụng theo hợp đồng có người phụ trách xác nhận hoặc được đánh dấu chưa xác nhận.
- [ ] License, role, permission và phạm vi dữ liệu được ghi thành các điều kiện khác nhau.
- [ ] Ca thử sử dụng tài khoản nghiệp vụ đại diện, không chỉ admin.
- [ ] Có ca thử từ chối và đọc lại dữ liệu để chứng minh không có thay đổi ngoài quyền.
- [ ] Số liệu được đối chiếu đúng dấu, kỳ, phiên bản và cấp chi tiết; tổng đúng không che lỗi phân bổ.
- [ ] Mọi điều kiện chưa đạt có người xử lý, bằng chứng cần bổ sung và ảnh hưởng bàn giao.
- [ ] Hồ sơ quy định lúc phải rà lại sau thay đổi phiên bản, kết nối, region, quyền dùng hay role.

## Tổng kết

Ma trận tính năng không trả lời đơn giản “SAP làm được không?”. Nó trả lời chính xác hơn: **hành vi này có thể được bàn giao cho người dùng nào, trên baseline nào, với điều kiện gì và bằng chứng nào**. Tách hỗ trợ, entitlement, region, cấu hình và quyền giúp tránh cả hai cực đoan: cam kết quá mức hoặc loại bỏ một phương án chỉ vì chưa cấu hình xong.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra từng trục; phải chọn lại đúng nhánh phiên bản và kiểm tra tình trạng hiện hành khi triển khai. Các dữ liệu, mã hồ sơ và kết quả thử của case study là giả lập học tập, không phải xác nhận landscape hay hợp đồng của một khách hàng.

1. [SAP Analytics Cloud — Feature Scope Description](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/92a4a76cf6ae454cbf55b73df1cc2f3d/9e6c27e1e0fa49939dbc1f701fbbe455.html). Tra phạm vi chức năng và lưu ý về thỏa thuận license, nền tảng và tích hợp với sản phẩm khác.
2. [SAP Analytics Cloud — Understand Licenses, Roles, and Permissions](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/72ae65446c7943be80905c1d83a57a4a.html). Tra quan hệ giữa loại license, role và quyền thao tác/đối tượng.
3. [SAP Analytics Cloud — Features by License Type for Planning Models](https://help.sap.com/docs/r/00f68c2e08b941f081002fd3691d86a7/release/en-US/20d92cebb9f94699949f99bd54a169bd.html). Đối chiếu từng tác vụ planning, loại license và các chú thích, không suy từ nhãn “planning” chung.
4. [SAP Datasphere — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US). Tra chức năng và cơ chế tích hợp theo connection type trước khi cam kết mode nạp.
5. [SAP S/4HANA Cloud Public Edition — Data Integration](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/c3a5da91691d4ebd89748d9f40af7a4c.html). Tra cơ sở trích xuất CDS được hỗ trợ trong ngữ cảnh Public Edition; tiếp tục kiểm tra từng đối tượng cụ thể.
6. [SAP Business Data Cloud — Data Center Availability](https://help.sap.com/docs/business-data-cloud/product-availability-information/data-center-availability-in-sap-business-data-cloud). Tra khả năng cung cấp theo thành phần, data center và những giới hạn vùng được ghi kèm.
