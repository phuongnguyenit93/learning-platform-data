# Kiểm tra catalog, vai trò và quyền truy cập ứng dụng

> **Trọng tâm bài học:** kiểm chứng đường truy cập từ catalog và vai trò tới KPI, ứng dụng chi tiết và tập chứng từ mà từng người dùng được phép xem. **Nguyên tắc cốt lõi:** tile xuất hiện hay tổng KPI khớp chưa đủ để nghiệm thu quyền; phải đối chiếu danh tính, quyền hiệu lực, tập khóa và cả ca được phép lẫn ca bị từ chối.

## Mục tiêu học tập

1. Phân biệt catalog, target mapping, space/page, vai trò và quyền dữ liệu.
2. Xác định đúng ứng dụng, phiên bản và cơ chế phân quyền cần kiểm tra.
3. Lập ma trận người dùng, chức năng, phạm vi tổ chức và kết quả mong đợi.
4. Đối chiếu KPI, chi tiết, điều hướng và xuất dữ liệu bằng bộ chứng từ có kiểm soát.
5. Phân loại lỗi và đề xuất thay đổi tối thiểu, có bằng chứng kiểm tra lại.

## 1. Bối cảnh và phạm vi

Một KPI trên SAP Fiori không chỉ cần cho ra số đúng. Nó phải cho **đúng người** xem **đúng phạm vi dữ liệu**, mở được các bước phân tích được phép và từ chối những bước không được phép. Một ảnh chụp tile đã xuất hiện hoặc một lần chạy thành công bằng tài khoản quản trị chưa chứng minh được điều đó.

Trong phạm vi SAP Data Analytics, bài này hướng dẫn kiểm tra đường đi từ nội dung launchpad đến ứng dụng phân tích và chứng từ nguồn. Kết quả cần là hồ sơ kiểm chứng có thể lặp lại, không phải danh sách vai trò được gán một cách hình thức.

Bài học không hướng dẫn cấp quyền sản xuất hàng loạt. Các phép thử phải diễn ra trên môi trường được cho phép, với tài khoản kiểm thử và dữ liệu phù hợp. Không dùng cách tắt kiểm tra quyền, cấp quyền rộng tạm thời hoặc đọc trực tiếp dữ liệu ngoài phạm vi để làm cho ca thử “xanh”.

## 2. Năm lớp cần phân biệt

### 2.1. Nội dung launchpad không đồng nghĩa với quyền dữ liệu

| Lớp | Câu hỏi kiểm tra | Bằng chứng nên thu thập |
|---|---|---|
| Danh tính và hệ thống | Đang chạy bằng người dùng nào, tenant/client nào? | Mã người dùng thử, hệ thống, thời điểm và kiểu kết nối |
| Nội dung và điều hướng | Người dùng được cung cấp ứng dụng nào, đường điều hướng nào? | Catalog, target mapping, space/page và gán vai trò thực tế |
| Khởi chạy và dịch vụ | Ứng dụng và các dịch vụ phụ thuộc có chạy được không? | App ID, dịch vụ thực tế, kết quả mở app và lỗi liên quan |
| Chức năng nghiệp vụ | Được xem, thay đổi hay thực hiện hành động nào? | Quyền chức năng, hoạt động được phép và ca từ chối |
| Phạm vi dữ liệu | Được xem chứng từ của công ty/đơn vị nào? | Hạn chế tổ chức, tập khóa chứng từ, tổng và kiểm tra âm |

Trong mô hình launchpad ABAP, catalog tập hợp nội dung ứng dụng; target mapping ánh xạ một intent tới ứng dụng đích. Space/page tổ chức bố cục truy cập. Vì vậy, đưa một tile lên page không thay thế việc cung cấp nội dung ứng dụng qua catalog và vai trò. Xem [SAP Help: About Launchpad Content](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/c0cb377b1b694116bc469622b258d0f1.html?locale=en-US).

**Ba kết luận không được suy diễn:**

- Có tile không chứng minh được dịch vụ và dữ liệu đều đã được cấp quyền đúng.
- Không có tile trên trang đầu không chứng minh rằng người dùng hoàn toàn không truy cập được app. Cần kiểm tra nội dung được gán và đường mở được phê duyệt, không chỉ bố cục trang.
- Lọc `Company Code = 1000` trong giao diện không chứng minh dữ liệu công ty khác đã được bảo vệ ở phía xử lý dữ liệu.

Đối với dự án kiểm thử, có thể diễn đạt điều kiện đạt như sau:

```text
Đạt truy cập theo yêu cầu
  = đúng danh tính + đúng đường ứng dụng
  + đủ quyền chức năng cần thiết
  + dữ liệu trả về nằm trong phạm vi được phê duyệt
  + các đường truy cập không được phép bị chặn
```

Đây là quy tắc nghiệm thu của bài học, không phải công thức thực thi quyền của SAP. Một ứng dụng có nhiều request và nhiều điểm kiểm tra; không được giả định tất cả đều dùng cùng một phép kiểm tra đơn giản.

### 2.2. Không trộn hai nhánh triển khai

| Nội dung | SAP S/4HANA Cloud Public Edition | SAP S/4HANA on-premise/Private Edition theo kiến trúc ABAP phù hợp |
|---|---|---|
| Điểm bắt đầu | Business user, business role, business catalog, các IAM app liên quan nếu phiên bản sử dụng | Người dùng, vai trò PFCG, catalog và các ứng dụng/dịch vụ trong role menu |
| Hạn chế nghiệp vụ | Restriction type/field và access category do nội dung hỗ trợ | Authorization object, field, activity; cơ chế dữ liệu của ứng dụng |
| Bố cục | Space/page theo công cụ được tenant cung cấp | Space/page và nội dung launchpad của phiên bản |
| Chẩn đoán | Ứng dụng IAM, thông tin quyền và công cụ hỗ trợ sẵn có trong tenant | Công cụ phân tích vai trò, intent và authorization trace được quản trị cho phép |
| Điều không nên làm | Yêu cầu người học chạy PFCG/SU53 như thể luôn có trong Public Edition | Áp dụng nguyên xi màn hình và thuật ngữ hạn chế của Public Edition |

Trong Public Edition, mô hình quyền dựa trên business role và nội dung được gán cho người dùng. Trong nhánh ABAP sử dụng PFCG, cần phân biệt quyền nội dung giao diện, quyền khởi chạy và quyền nghiệp vụ; cấu hình front-end embedded hay tách riêng cũng ảnh hưởng nơi kiểm tra. Xem [Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html) và [SAP Learning: Explaining SAP Fiori Authorization Model](https://learning.sap.com/courses/exploring-the-authorization-concept-for-sap-fiori-on-sap-s-4hana/explaining-sap-fiori-authorization-model).

Chọn **một nhánh chính** khi thực hành. Ghi rõ sản phẩm, release và topology vào hồ sơ. Các tên màn hình có thể khác theo phiên bản; khi không tìm thấy công cụ, đối chiếu tài liệu của đúng phiên bản thay vì chuyển sang một công cụ có tên gần giống.

## 3. Đường kiểm chứng từ tile đến chứng từ

```mermaid
flowchart TD
    A["Chốt người dùng thử và hệ thống"] --> B["Chốt app ID và phiên bản"]
    B --> C["Kiểm tra catalog được gán"]
    C --> D["Kiểm tra target mapping hoặc đường mở"]
    D --> E["Kiểm tra space và page"]
    E --> F["Đăng nhập bằng tài khoản thử"]
    F --> G{"Mở ứng dụng được không?"}
    G -->|Không| H["Phân loại nội dung, định tuyến, dịch vụ hoặc quyền"]
    G -->|Có| I["Chạy KPI với bộ lọc đã chốt"]
    I --> J["Đối chiếu tổng trong phạm vi quyền"]
    J --> K["Đối chiếu khóa và số dòng chi tiết"]
    K --> L["Thử điều hướng, value help và xuất dữ liệu"]
    L --> M["Thử phạm vi không được phép"]
    M --> N{"Đủ bằng chứng và đúng kỳ vọng?"}
    N -->|Không| O["Ghi lỗi, sửa tối thiểu và chạy lại"]
    H --> O
    O --> F
    N -->|Có| P["Chốt hồ sơ nghiệm thu"]
```

Sơ đồ là trình tự kiểm thử, không phải sơ đồ mạng SAP. Nhánh “mở app không được” chưa cho biết thiếu quyền gì. Lỗi cấu hình điều hướng, thiếu dịch vụ hoặc sự cố kỹ thuật cũng có thể biểu hiện tương tự lỗi phân quyền.

## 4. Chuẩn bị hồ sơ trước khi thử

### 4.1. Nhận diện chính xác ứng dụng

Không kiểm tra bằng tên hiển thị như “Doanh thu” một cách độc lập. Hai tile có thể cùng tên nhưng khác query, tham số mặc định hoặc đích điều hướng. Với mỗi ứng dụng, ghi:

- App ID hoặc định danh ứng dụng nội bộ đã được chủ quản xác nhận.
- Sản phẩm, release, môi trường, client/tenant và front-end topology nếu có.
- Catalog chứa nội dung; intent/target mapping hoặc đường mở tương ứng.
- Query/CDS/nguồn phân tích thực tế và các dịch vụ phụ thuộc của app.
- Ứng dụng chi tiết hoặc chứng từ được mở khi drill-down.
- Danh tính dùng ở phía nguồn: người dùng cuối hay tài khoản kỹ thuật của kết nối.
- Bộ lọc, biến, variant, tiền tệ, đơn vị, kỳ dữ liệu và thời điểm chốt dữ liệu.

Với ứng dụng chuẩn SAP, chọn đúng sản phẩm và release trong SAP Fiori Apps Reference Library, sau đó xem thông tin triển khai. Thư viện hỗ trợ tìm các yêu cầu kỹ thuật và nội dung SAP cung cấp; nó không cho biết hệ thống khách hàng đã cấu hình và gán quyền thực tế ra sao. Với app tùy chỉnh, cần bổ sung tài liệu triển khai của chính app. Tham khảo [SAP Fiori Apps Reference Library – User Guide](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/5a8c8240cd43410ea3e3ea6cb901dab7.html).

Đừng tự điền tên OData/InA/CDS theo trí nhớ. Ghi tên thật từ thông tin triển khai và hệ thống được phép kiểm tra. Bài này không quy định một service duy nhất cho mọi KPI.

### 4.2. Chốt hợp đồng quyền với chủ sở hữu nghiệp vụ

Mô tả yêu cầu bằng một câu kiểm tra được:

> Nhân viên phân tích công ty 1000 được xem doanh thu thử nghiệm của công ty 1000 trong kỳ đã chốt, được mở các chứng từ trong cùng phạm vi và xuất dữ liệu đã được phê duyệt; không được xem chứng từ hay thông tin định danh của công ty 2000.

Câu này còn cần các quyết định cụ thể: có được xem tổng toàn tập đoàn không, có được xem tên công ty khác trong value help không, xuất được dữ liệu gì, có được xem thông tin khách hàng không? Nếu chủ sở hữu chỉ cho phép tổng mà không cho chi tiết, phải viết điều đó thành yêu cầu riêng. Không tự biến “chỉ xem tổng” thành “được xem toàn bộ chứng từ”.

Hồ sơ nên có một hàng cho từng kết hợp: **người dùng – ứng dụng/chức năng – phạm vi – kết quả mong đợi**. Vai trò là phương tiện thực hiện yêu cầu, không phải bản thân yêu cầu.

### 4.3. Giữ bộ dữ liệu và phiên thử ổn định

Trước khi so sánh hai tài khoản, cố định snapshot dữ liệu hoặc thời điểm chốt. Bỏ các variant cá nhân không thuộc ca thử; ghi lại mọi bộ lọc bắt buộc. Với KPI có tile động, kiểm tra số trên tile và số trong ứng dụng riêng biệt vì có thể khác thời điểm làm mới hoặc đường lấy dữ liệu.

Dùng hồ sơ trình duyệt riêng cho các tài khoản thử hoặc đăng xuất/đăng nhập lại theo quy trình hệ thống sau thay đổi quyền. Ghi thời điểm quyền có hiệu lực và thời điểm mở phiên mới. Không coi việc bấm refresh là bằng chứng chắc chắn rằng phiên đang phản ánh quyền mới.

## 5. Ví dụ hoàn chỉnh: hồ sơ kiểm chứng truy cập KPI theo công ty

### 5.1. Bộ chứng từ giả lập

Tất cả mã người dùng, role, app và chứng từ dưới đây là **giả lập phục vụ học tập**, không phải định danh chuẩn SAP. Giả sử một ứng dụng phân tích tùy chỉnh `APP_REV_TEST` có KPI “Doanh thu thuần thử nghiệm”. KPI cộng đóng góp doanh thu có dấu của các dòng đã được xác nhận trong kỳ `2026-11`. Mọi dòng dùng cùng tiền tệ, không có quy đổi, thuế, phân bổ hay khác biệt thời gian ghi nhận.

Đơn vị trong bảng và KPI là **triệu VND**. Khóa dòng duy nhất là `(CompanyCode, FiscalYear, Document, Item)`. Trong bộ thử này mỗi chứng từ có một dòng và năm tài chính là `2026`; không suy rộng điều đó cho chứng từ SAP thực tế.

| Mã dòng | Công ty | Chứng từ | Khoản mục | Đóng góp có dấu | Ghi chú |
|---|---|---|---|---:|---|
| T01 | 1000 | D1001 | 001 | 120 | Doanh thu |
| T02 | 1000 | D1002 | 001 | 80 | Doanh thu |
| T03 | 1000 | D1003 | 001 | -20 | Điều chỉnh giảm |
| T04 | 1000 | D1004 | 001 | 30 | Ghi nhận trước khi đảo |
| T05 | 1000 | D1005 | 001 | -30 | Đảo T04 |
| T06 | 2000 | D2001 | 001 | 90 | Doanh thu |
| T07 | 2000 | D2002 | 001 | -10 | Điều chỉnh giảm |
| T08 | 2000 | D2003 | 001 | 50 | Ghi nhận trước khi đảo |
| T09 | 2000 | D2004 | 001 | -50 | Đảo T08 |

Các kết quả nguồn đã chốt cho bộ thử:

```text
Công ty 1000: 120 + 80 - 20 + 30 - 30 = 180 triệu VND; 5 dòng
Công ty 2000: 90 - 10 + 50 - 50 = 80 triệu VND; 4 dòng
Hai công ty: 180 + 80 = 260 triệu VND; 9 dòng
Công ty 3000: không có dòng nào trong snapshot
```

T04/T05 và T08/T09 vẫn được giữ trong tập chi tiết vì định nghĩa KPI thử là tổng đóng góp có dấu của các dòng trong snapshot. Nếu ứng dụng thực tế loại bỏ cặp đảo hoặc sử dụng chỉ tiêu khác, phải xây lại kết quả nguồn tương ứng trước khi kiểm thử quyền. Không áp dụng định nghĩa thử này cho mọi báo cáo doanh thu chuẩn SAP.

**Bẫy đối chiếu:** nếu người dùng công ty 1000 nhìn thấy thêm T08/T09, tổng vẫn là `180` vì `50 - 50 = 0`, nhưng đã có bảy dòng và rò rỉ hai chứng từ công ty 2000. Vì vậy, tổng đúng là điều kiện cần chứ không đủ.

### 5.2. Ma trận yêu cầu và người dùng thử

Tên `R_*` dưới đây là nhãn role trong thiết kế thử; quản trị viên ánh xạ chúng sang cơ chế thật của hệ thống. Không tạo chúng bằng cách sao chép quyền quản trị.

| Người dùng | Gói quyền giả lập dự kiến | Phạm vi được phê duyệt | Kết quả đọc kỳ 2026-11 |
|---|---|---|---|
| U1000 | R_REV_1000 | Chỉ công ty 1000 | 180; đúng T01–T05 |
| U2000 | R_REV_2000 | Chỉ công ty 2000 | 80; đúng T06–T09 |
| UGROUP | R_REV_GROUP | Cả 1000 và 2000 | 260; đúng T01–T09 |
| UOVERLAP | R_REV_1000 + R_REV_2000 | Theo đề bài chỉ được 1000 | Cần phát hiện quyền thực tế có thể rộng hơn yêu cầu |
| UNONE | Không có quyền sử dụng app này | Không được mở app và đọc dữ liệu | Bị từ chối theo cơ chế ứng dụng |
| UEMPTY | R_REV_3000 | Chỉ công ty 3000 | Tập rỗng hợp lệ; không có dòng công ty khác |

UGROUP là tài khoản kiểm thử đã được phê duyệt phạm vi hai công ty, không phải quản trị viên. UEMPTY là đối chứng cho “có quyền nhưng không có dữ liệu”. Không dùng kết quả rỗng của UEMPTY để suy luận rằng UNONE đã được bảo vệ đúng.

Với UOVERLAP, cần ghi hai cột riêng:

- **Yêu cầu:** chỉ công ty 1000, kỳ vọng nghiệp vụ là 180 và năm dòng.
- **Quan sát thực tế cần kiểm chứng:** nếu các quyền có liên quan được cộng gộp, có thể là 260 và chín dòng. Khi đó bài kiểm thử phải **FAIL**, dù mỗi role riêng lẻ có vẻ hợp lý.

Trong Public Edition, SAP cảnh báo việc gán nhiều business role có thể làm mở rộng/ghi đè tác dụng hạn chế của role khác. Đừng coi một role “hạn chế hơn” là lớp phủ tự động thu hẹp quyền đã được role khác cấp. Phải kiểm tra quyền hiệu lực của toàn bộ tập role, theo access category và restriction liên quan. Xem [How to Define Authorizations Based on Restrictions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/c926d691d7144f7dba16f8e12ad81d28.html?locale=en-US&state=PRODUCTION&version=2608.500).

### 5.3. Bốn quyết định thiết kế hồ sơ

1. **Tách yêu cầu khỏi role đang gán.** Yêu cầu của UOVERLAP vẫn là công ty 1000, dù cấu hình hiện tại có hai role. Nhờ vậy, người kiểm thử phát hiện cấp rộng hơn nhu cầu thay vì sửa kỳ vọng thành 260 để hợp thức hóa cấu hình.
2. **Đối chiếu bộ ba tổng, số dòng và tập khóa.** Tổng 180 không phát hiện T08/T09 triệt tiêu; tập khóa mới chứng minh được không có chứng từ ngoài quyền. Các khóa dùng đủ cấp hạt đã chốt, không chỉ số chứng từ có thể trùng giữa công ty hoặc năm.
3. **Có cả đối chứng dương, âm và rỗng hợp lệ.** U1000 chứng minh ứng dụng hoạt động trong phạm vi; UNONE chứng minh ca từ chối khởi chạy; UEMPTY chứng minh dữ liệu rỗng không tự mang nghĩa bị từ chối. Ba kết quả không thay thế nhau.
4. **Kiểm tra từng đường đọc liên quan.** KPI, drill-down, value help và export có đặc tả riêng. Một tổng đúng không cho phép bỏ qua chứng từ bị lộ trong file xuất hoặc app đích.

### 5.4. Sản phẩm đầu ra: phiếu nghiệm thu và nhánh sửa quyền

Phiếu dưới đây là **kết quả giả lập trên giấy**, không phải bằng chứng đã chạy trên SAP tenant. Dùng nhánh Public Edition để lập thiết kế; các nhãn R_* phải được quản trị ánh xạ sang business role, catalog/IAM app và restriction thật sau khi xác nhận release. Đầu vào chung là APP_REV_TEST, snapshot `TEST_2026_11_V1`, kỳ `2026-11`, triệu VND và bộ chứng từ T01–T09. Hợp đồng trong ví dụ cho phép người dùng 1000 đọc và xuất đúng các dòng công ty 1000, mở chứng từ nguồn cùng phạm vi; value help công ty chỉ liệt kê phạm vi đã được phê duyệt. Không thử thao tác ghi.

| Ca | Điều kiện và thao tác (Given–When) | Kết quả bắt buộc (Then) | Quan sát giả lập và quyết định |
|---|---|---|---|
| C01 | U1000, mở đúng app và chạy kỳ đã chốt, không dùng lọc 1000 để che dữ liệu | 180; 5 dòng T01–T05 | 180; T01–T05: PASS cho đường đọc này |
| C02 | U1000, thử công ty 2000 và mở T06 bằng các đường đã được phép kiểm thử | Không lộ T06–T09; phản hồi từ chối/rỗng đúng đặc tả | Không trả dòng 2000, T06 bị từ chối: PASS cho các ca âm đã chọn |
| C03 | U1000, mở T01, value help và xuất tập đã chốt | T01 mở đúng; value help chỉ 1000; file chi tiết đúng T01–T05, tổng 180 | Cả ba đầu ra khớp: PASS, không suy ra mọi app khác cũng đạt |
| C04 | UOVERLAP còn hai role, chạy không thêm bộ lọc công ty | Chỉ 180 và T01–T05 theo yêu cầu | Quan sát 260; T01–T09: FAIL, mở lỗi quyền chồng lấn |
| C05 | UNONE mở app; UEMPTY chạy trên snapshot không có công ty 3000 | UNONE bị từ chối khởi chạy; UEMPTY mở được và không có dòng | Hai quan sát khớp: PASS cho hai ca riêng, không gộp thành một kết luận quyền dữ liệu |
| C06 | U2000 và UGROUP chạy cùng kỳ, trước và sau sửa role liên quan | U2000: 80 và T06–T09; UGROUP: 260 và T01–T09 | Hai bộ kết quả giữ nguyên: PASS hồi quy, không cộng theo số role |

**Luồng đầu-cuối:** chốt hợp đồng → kiểm tra app/catalog/role và hạn chế hiệu lực → thực hiện C01–C06 → mở lỗi C04 → chủ quản phê duyệt gỡ hoặc thu hẹp đúng nguồn quyền 2000 của UOVERLAP → quản trị thực hiện và xác nhận hiệu lực → tạo phiên thử phù hợp → chạy lại C04 cùng các ca dương/âm, drill-down và export tương ứng. Trong lần chạy lại giả lập, UOVERLAP chỉ còn 180 và T01–T05, mở T01 được, không đọc T06 và file xuất không có dòng 2000; C06 vẫn khớp. Khi đó có thể đóng lỗi C04 cho phạm vi thử đã ghi, không ký duyệt cho các đường chưa thử.

**Ngoại lệ cần chặn:** nếu C01 trả 180 nhưng có T08/T09, quyết định vẫn là FAIL vì có bảy dòng, gồm hai dòng ngoài quyền; nếu dịch vụ chưa hoạt động khiến C02 không mở được, ghi BLOCKED và chạy lại sau sửa kỹ thuật, không tính đó là ca từ chối quyền PASS. Hồ sơ bàn giao giữ cả quan sát trước/sau, thay đổi quyền được duyệt, danh tính phiên và bằng chứng ở nơi người nhận được phép xem. Các bước triển khai và bộ ca runtime chi tiết nằm ở mục 6–8.

## 6. Kiểm tra catalog và đường mở ứng dụng

### 6.1. Kiểm tra từ ứng dụng ngược về người dùng

1. Chốt app cụ thể và đúng phiên bản theo mục 4.
2. Xác định nội dung được phân phối để khởi chạy app: tile và target mapping tương ứng, hoặc cơ chế mở được sản phẩm hỗ trợ.
3. Kiểm tra business catalog thực tế chứa nội dung đó. Với nhánh dùng technical catalog/business catalog, phân biệt nội dung gốc và tham chiếu trong catalog nghiệp vụ.
4. Kiểm tra catalog có nằm trong role thực tế của người dùng không; đừng chỉ đọc role template.
5. Kiểm tra space/page dự kiến và nội dung của page. Đối chiếu với catalog để tìm trường hợp bố cục có tile nhưng nội dung không khả dụng cho người dùng.
6. Mở launchpad bằng chính tài khoản thử, tìm app theo các đường được dự án cho phép và ghi kết quả.
7. Mở app bằng đường điều hướng đã chốt; xác nhận đúng app và tham số, không chỉ trùng tiêu đề.

Nếu app không nằm trên trang đầu nhưng vẫn mở được từ đường được cấp quyền, có thể đây là vấn đề bố cục hoặc trải nghiệm, không phải quyền dữ liệu. Ngược lại, tile nhìn thấy nhưng mở sai app là lỗi cần chặn trước khi đối chiếu KPI.

### 6.2. Nhánh Public Edition

Dùng các ứng dụng quản trị business role/business user sẵn có trong tenant để kiểm tra role thực tế, catalog và hạn chế liên quan. Nếu release sử dụng IAM app hoặc app authorization variant để tinh chỉnh quyền, ghi rõ đối tượng và cấu hình thực tế. Không giả định chỉ một business catalog luôn biểu diễn đầy đủ mọi hành động của app.

Trong các màn hình hạn chế, xác định access category và restriction field thật sự áp dụng. Quyền read, write và value help là những khía cạnh cần xem xét riêng; chúng không được suy ra chỉ từ tên role “Display”. Tài liệu SAP trình bày các access category trong [Authorization Basics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/3461653ff5cc4cb1b13e578cadc412bb.html).

Bảng chụp cấu hình tối thiểu nên chứa: role thực tế, catalog/IAM app liên quan, access category, restriction type/field, giá trị và người dùng được gán. Các trường không được catalog hỗ trợ không thể tự biến thành hạn chế chỉ bằng cách viết chúng vào tài liệu kiểm thử.

### 6.3. Nhánh PFCG/ABAP phù hợp

Kiểm tra catalog trong role menu, các ứng dụng/dịch vụ phụ thuộc được đưa vào và các giá trị quyền nghiệp vụ đã duy trì. SAP mô tả lựa chọn **Include Applications** để bao gồm authorization defaults của ứng dụng khi gán business catalog vào role; không được coi việc chỉ thêm catalog là đã hoàn tất mọi bước duy trì quyền. Xem [Assign Business Catalogs to Roles](https://help.sap.com/docs/PRODUCT_ID/a7b390faab1140c087b8926571e942b7/1fb206d06c074c068edf1418cf301899.html).

Trong hệ thống embedded, các thành phần front-end/back-end có thể cùng hệ thống; với front-end tách riêng, hồ sơ phải ghi nơi kiểm tra mỗi thành phần và ánh xạ người dùng. Không yêu cầu người thử tự cấp role ở cả hai nơi theo một công thức chung. Việc sinh/cập nhật profile và so sánh gán người dùng, nếu cần cho cấu hình đã chọn, thuộc trách nhiệm quản trị có kiểm soát.

Nếu vai trò có trong thiết kế nhưng chưa có hiệu lực tại runtime, không sửa KPI để bù cho vấn đề đó. Đưa hồ sơ vai trò và quan sát runtime cho người quản trị xử lý theo quy trình thay đổi.

## 7. Kiểm tra quyền chức năng và phạm vi dữ liệu

### 7.1. Không chỉ đọc tên role

Với U1000, hãy truy ngược từ yêu cầu “chỉ công ty 1000” đến trường hạn chế hoặc kiểm tra dữ liệu thật của ứng dụng. Nếu dữ liệu được bảo vệ qua tổ chức bán hàng, profit center hoặc một ánh xạ khác, phải chứng minh ánh xạ đó bao phủ đúng chứng từ mong muốn. Không khẳng định một restriction mang tên “company” tồn tại cho mọi app.

Kiểm tra tất cả role có liên quan đang được gán, kể cả role dùng cho một công việc khác nhưng cấp cùng quyền. Lập bảng chênh lệch:

| Câu hỏi | Cách chứng minh |
|---|---|
| Role nào cấp khả năng đọc app? | Liên kết app → nội dung/quyền → role → người dùng |
| Role nào cấp phạm vi 1000? | Trường/giá trị hiệu lực liên quan và ca chạy U1000 |
| Có role khác mở rộng tới 2000 không? | So sánh toàn bộ tập role và kiểm tra âm trên T06–T09 |
| Người dùng có quyền thay đổi ngoài yêu cầu không? | Kiểm tra hành động được phê duyệt bằng ca thử an toàn |
| Sau thu hồi, quyền còn có hiệu lực không? | Phiên thử mới, thời điểm rõ ràng và chạy lại ca từ chối |

Một vai trò không cấp quyền viết không bảo đảm toàn bộ người dùng chỉ có quyền đọc nếu vai trò khác vẫn cấp hành động viết liên quan. Các thay đổi thực sự trên chứng từ chỉ được kiểm thử bằng dữ liệu thử và có kế hoạch khôi phục; không thử trên chứng từ sản xuất.

### 7.2. Với nguồn CDS và ứng dụng phân tích

ABAP CDS có cơ chế access control bằng DCL để hạn chế dữ liệu đọc theo người dùng. Quyền mở app không thay thế cơ chế này. Khi điều tra sai phạm vi, ghi query/entity tiêu thụ thực tế và chuyển cho người phụ trách xác minh access control ở lớp được đọc; không kết luận “có DCL ở view nguồn nên mọi view phía trên tự được bảo vệ”. SAP nêu rằng access control không tự động kế thừa lên các lớp trên của mô hình CDS. Xem [SAP Help: Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept).

Người kiểm thử không cần tự viết DCL trong bài này. Công việc là chứng minh đầu ra và chỉ ra nơi cần điều tra, chẳng hạn:

```text
U1000 / APP_REV_TEST / kỳ 2026-11
- Tổng mong đợi: 180 triệu VND
- Tập khóa mong đợi: T01, T02, T03, T04, T05
- Quan sát: tổng 180, có thêm khóa T08 và T09
- Kết luận: sai phạm vi dữ liệu, dù tổng khớp
- Cần điều tra: query/entity tiêu thụ và quyền hiệu lực của U1000
```

### 7.3. Khi điều hướng hoặc kết nối sang hệ thống khác

Nếu KPI dẫn sang ứng dụng chứng từ, có hai câu hỏi độc lập: người dùng có được mở ứng dụng đích không, và ứng dụng đích có chỉ trả dữ liệu đúng phạm vi không? Giữ nguyên khóa chứng từ khi ghi nhận lỗi; đừng chỉ ghi “drill-down hỏng”.

Nếu dữ liệu đi qua SAP Datasphere, BW/4HANA, SAP Business Data Cloud hoặc SAP Analytics Cloud, không coi catalog Fiori là bằng chứng phân quyền của toàn chuỗi. Với từng chặng trong phạm vi dự án, ghi người dùng thực thi, kiểu kết nối, nguồn dữ liệu và cơ chế giới hạn được cấu hình. Kiểm tra bằng tài khoản kỹ thuật của kết nối không thay thế kiểm tra trải nghiệm người dùng cuối. Bài này dừng ở xác minh ranh giới đó, không cấu hình quyền của các nền tảng khác.

## 8. Chạy ma trận kiểm thử runtime

### 8.1. Bộ ca cho U1000

Các kỳ vọng dưới đây áp dụng cho hợp đồng quyền ở mục 4 và bộ thử ở mục 5. Những tính năng app không hỗ trợ phải ghi **N/A có lý do**, không đánh dấu PASS như thể đã thực thi.

| Mã ca | Thao tác trong môi trường thử | Kết quả mong đợi | Bằng chứng cần có |
|---|---|---|---|
| A01 | Mở launchpad bằng U1000 | Đúng danh tính, hệ thống và nội dung dự kiến | Danh tính, thời điểm, page/catalog liên quan |
| A02 | Mở APP_REV_TEST | Đúng ứng dụng; không chuyển nhầm variant/query | App ID, đường mở, bộ lọc |
| A03 | Chạy không tự thêm bộ lọc công ty để “giấu” dữ liệu | Chỉ T01–T05; tổng 180 | Tổng, số dòng, tập khóa |
| A04 | Nếu app cho phép, chọn công ty 1000 | Tổng 180; cùng tập khóa | Bộ lọc và đầu ra |
| A05 | Thử công ty 2000 bằng chức năng hợp lệ đã được cho phép kiểm thử | Không trả T06–T09; phản hồi theo thiết kế | Kết quả âm, không chụp dữ liệu nhạy cảm không cần thiết |
| A06 | Mở chi tiết T01 | Đúng chứng từ công ty 1000 và đúng số | Khóa, tiền tệ, nguồn đích |
| A07 | Thử mở chứng từ T06 qua đường ứng dụng đã chốt | Từ chối/không lộ nội dung theo thiết kế | Danh tính, đường thử, kết quả |
| A08 | Mở value help công ty/đơn vị liên quan | Đúng yêu cầu riêng đã phê duyệt | Danh sách quan sát và yêu cầu đối chiếu |
| A09 | Xuất dữ liệu nếu được yêu cầu và app hỗ trợ | Phạm vi cột/dòng theo hợp đồng; không thêm T06–T09 | File thử được bảo vệ, số dòng và tập khóa |
| A10 | Đối chiếu tile động với app sau làm mới đã kiểm soát | Cùng định nghĩa, snapshot và phạm vi, hoặc khác biệt được giải thích | Thời điểm, bộ lọc, hai giá trị |

A05/A07 là kiểm tra âm đã được chủ quản cho phép trên tài khoản và chứng từ thử. Không dò đoán endpoint, thử vượt rào hay dùng tài khoản của người khác. Nếu app xử lý phạm vi ngoài quyền bằng thông báo hoặc tập rỗng thay vì cùng một mã lỗi, đánh giá theo đặc tả đã chốt; không bắt buộc một HTTP status cho mọi trường hợp.

**Xuất dữ liệu:** không có một công tắc quyền export chung cho mọi Fiori app. Xác định chức năng app thực tế và chính sách của dự án. File xuất có thể có khác biệt về tổng dòng, dòng tổng hoặc cấu trúc so với bảng màn hình; cần xác định cấp hạt và tập khóa trước khi so sánh. Không gửi file chứng từ cho người ngoài chỉ để báo lỗi.

**Value help:** tên công ty hoặc khách hàng cũng có thể là thông tin cần bảo vệ. Ngược lại, dự án có thể cho phép danh sách danh mục rộng hơn dữ liệu giao dịch. Chỉ kết luận lộ quyền sau khi đối chiếu với yêu cầu value help cụ thể, không áp một quy tắc duy nhất cho mọi trường.

### 8.2. So sánh người dùng mà không trộn kết quả

Chạy cùng snapshot, cùng định nghĩa KPI và cùng bộ tham số cho U1000, U2000, UGROUP. Không cộng số hai lần nếu một chứng từ được nhiều role cùng cấp quyền đọc. Phép kiểm tra của bài là tập chứng từ được phép, không phải tổng số lần cấp quyền.

```text
Tập(U1000)  = {T01,T02,T03,T04,T05}
Tập(U2000)  = {T06,T07,T08,T09}
Tập(UGROUP) = hợp của hai tập, gồm 9 phần tử khác nhau
KPI(UGROUP) = 260, không phải 440 hay một tổng theo số role
```

Nếu quan sát U1000 là `180; 7 dòng`, hãy dừng nghiệm thu quyền. Nếu quan sát UGROUP là `260; 9 dòng` nhưng U1000 lại `260; 9 dòng`, chỉ tài khoản tổng hợp đạt; không được dùng kết quả đó để ký duyệt cho tài khoản hạn chế.

### 8.3. Mẫu biên bản một ca

```yaml
# Mẫu bằng chứng học tập, không phải cấu hình SAP để import.
case_id: A03
environment: TEST
user: U1000
app: APP_REV_TEST
snapshot: TEST_2026_11_V1
period: 2026-11
unit: million_VND
expected_total: 180
expected_rows: 5
expected_keys: [T01, T02, T03, T04, T05]
observed_total: null
observed_rows: null
observed_keys: []
result: NOT_RUN
role_set_at_execution: []
execution_time: null
evidence_reference: null
```

Chỉ điền `PASS` sau khi có quan sát. Giữ phân biệt `NOT_RUN`, `BLOCKED`, `FAIL` và `PASS`. Khi một ca bị chặn do dịch vụ chưa hoạt động, không thể coi dữ liệu không xuất hiện là ca phân quyền âm đã đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả cần phân biệt | Cách xác minh và sửa cụ thể |
|---|---|---|
| Không thấy tile nên xin thêm quyền dữ liệu ngay | Bố cục, cá nhân hóa, catalog hoặc gán role có thể sai; cấp thêm dữ liệu không sửa đúng lớp | Kiểm tra nội dung được cấp và đường mở hợp lệ; sửa page hoặc gán nội dung thiếu theo phê duyệt, chỉ đổi quyền dữ liệu khi có bằng chứng |
| Thấy tile nhưng không điều hướng được, sửa query để thử | Target mapping, tham số hoặc cấu hình đích có thể sai; chưa hề tới bước đọc query cần đối chiếu | Xác định intent/app đích và lỗi; sửa mapping hoặc tham số không khớp tài liệu triển khai rồi mở lại đúng app |
| App mở nhưng request lỗi, cấp role rộng để hết lỗi | Có thể do dịch vụ, kết nối, quyền khởi chạy hoặc lỗi kỹ thuật; role rộng có thể làm lộ dữ liệu | Xác định request và danh tính thực thi; quản trị sửa đúng dịch vụ/kết nối hoặc quyền tối thiểu đã xác minh, rồi chạy lại cả ca âm |
| App trả rỗng nên ghi quyền PASS | Không dữ liệu, sai kỳ/bộ lọc hoặc quyền đều có thể gây rỗng; lỗi kỹ thuật cũng có thể chặn phép thử | So sánh snapshot, UEMPTY và tài khoản dương; sửa kỳ/bộ lọc sai hoặc xử lý blocker, chỉ công nhận rỗng khi quyền và dữ liệu nguồn đã được xác nhận |
| Tổng đúng nhưng bỏ qua khóa ngoài quyền | Dòng có dấu trái nhau có thể triệt tiêu; T08/T09 lộ dữ liệu dù tổng vẫn 180 | Đối chiếu tập khóa; điều tra quyền hiệu lực/query tiêu thụ và thu hẹp nguồn cấp sai, chạy lại để chỉ còn T01–T05 |
| Tổng vượt kỳ vọng nên thêm variant 1000 và giữ mọi role | Role chồng lấn có thể mở phạm vi, hoặc mô hình nhân dòng; variant không thu hồi quyền | Kiểm tra tập chứng từ trước; sửa role làm rộng phạm vi theo phê duyệt nếu đó là nguyên nhân, hoặc sửa mô hình nhân dòng; thử lại khi không dùng variant che dữ liệu |
| KPI đọc được nên bỏ qua lỗi mở chứng từ | App đích, khóa truyền hoặc quyền dữ liệu đích khác; luồng truy vết nguồn chưa đạt yêu cầu | Kiểm tra yêu cầu drill-down, app đích và khóa; sửa mapping hoặc quyền xem đúng công ty, kiểm tra T01 mở được và T06 không lộ dữ liệu |
| Xem được nhưng xuất bị chặn nên cấp thêm quyền viết | Export có thể không hỗ trợ hoặc có chính sách/quyền riêng; quyền viết không phải cách sửa mặc định | Đối chiếu đặc tả export; ghi N/A nếu ngoài yêu cầu, hoặc duy trì đúng khả năng export được phép và so lại tập khóa file |
| Sau thu hồi chỉ refresh trang rồi kết luận xong | Phiên/cơ chế hiệu lực, role khác hoặc dữ liệu lưu trước có thể gây quan sát sai | Dùng phiên mới theo quy trình, kiểm tra toàn bộ role; sửa nguồn quyền còn hiệu lực và phân biệt file đã tải với truy cập mới |
| Chỉ admin chạy được nhưng lấy làm bằng chứng nghiệm thu | Chưa có bộ quyền tối thiểu hợp lệ cho người dùng; kết quả admin che thiếu quyền hoặc sai phạm vi | Lập lại ca bằng tài khoản nghiệp vụ; điều chỉnh đúng quyền đã xác minh và chỉ ký duyệt khi ca dương/âm của tài khoản đó đạt |

Trên hệ thống ABAP cho phép, quản trị viên có thể dùng SU53 hoặc STAUTHTRACE để điều tra kiểm tra quyền thiếu. SU53 phản ánh các kiểm tra thất bại gần nhất, không phải hồ sơ toàn bộ đường truy cập; trace phải gắn đúng người dùng và thao tác. Chỉ ghi trace trong phạm vi và thời gian cần thiết, bảo vệ log thu được. Xem [SAP Learning: Troubleshooting Authorization Checks](https://learning.sap.com/courses/exploring-the-authorization-concept-for-sap-s-4hana-and-sap-business-suite/troubleshouting-authorization-checks).

Một dòng trace thất bại không tự động chứng minh cần cấp quyền đó. Có thể ứng dụng kiểm tra khả năng tùy chọn rồi vẫn hoạt động theo thiết kế. Người phân tích cần liên hệ lỗi với hành động nghiệp vụ bắt buộc và quan sát đầu ra. Trong Public Edition, dùng công cụ IAM/hỗ trợ do tenant cung cấp thay vì yêu cầu người học chạy các transaction quản trị không sẵn có.

**Nguyên tắc sửa:** sửa đúng lớp gây lỗi và đúng phạm vi. Nếu người dùng cần thêm app chứng từ, xem xét nội dung/quyền của app đích. Nếu người dùng thấy dữ liệu 2000 ngoài yêu cầu, loại bỏ hoặc thu hẹp quyền làm rộng phạm vi. Đừng “sửa” bằng variant mặc định công ty 1000; variant không thay thế bảo vệ dữ liệu.

## 9. Tiêu chí nghiệm thu và hồ sơ bàn giao

### 9.1. Tiêu chí có thể kiểm tra được

Đối với U1000 trong tình huống thử, chỉ kết luận đạt khi:

- Đã xác nhận danh tính và môi trường, không dùng phiên quản trị.
- APP_REV_TEST được cung cấp và mở đúng đường dự kiến.
- Kỳ 2026-11 trả 180 triệu VND, năm dòng, đúng toàn bộ khóa T01–T05.
- Không có T06–T09 trong KPI, chi tiết hay file xuất thuộc phạm vi yêu cầu.
- Mở chứng từ T01 thành công; chứng từ T06 không lộ dữ liệu qua đường thử đã phê duyệt.
- Hành vi value help, export và hành động thay đổi khớp đặc tả riêng.
- Những ca bị chặn hoặc chưa chạy được công khai, không bị tính thành PASS.
- Sau thay đổi quyền, các ca dương và âm đã được chạy lại bằng phiên phù hợp.

Kết quả đúng với tài khoản tổng hợp không thay thế kết quả của tài khoản hạn chế. Một app không trả dữ liệu cho bất kỳ ai cũng không đạt: phải có cả ca được phép thành công và ca không được phép bị chặn.

### 9.2. Hồ sơ đủ để người khác chạy lại

Bàn giao một gói bằng chứng gồm:

1. Yêu cầu quyền đã được chủ quản xác nhận và người phê duyệt.
2. App ID, release, môi trường, nguồn phân tích và ứng dụng đích.
3. Tập role thực tế ở thời điểm chạy; hạn chế liên quan và thay đổi đã thực hiện.
4. Snapshot, định nghĩa KPI, đơn vị, cấp hạt và bộ lọc.
5. Ma trận ca thử, thời điểm, kết quả mong đợi/quan sát và trạng thái.
6. Tổng, số dòng, tập khóa trong phạm vi được phép; thông tin lỗi tối thiểu cần điều tra.
7. Các vấn đề còn mở, chủ xử lý và điều kiện chạy lại.

Dùng mã người dùng thử hoặc định danh đã che khi chia sẻ rộng. Log có thể chứa thông tin hệ thống và dữ liệu nghiệp vụ; chỉ đưa vào nơi nhận đã được cho phép. Người đọc báo cáo không nhất thiết được quyền xem toàn bộ file chứng từ đính kèm.

### 9.3. Kiểm tra lại sau thay đổi

Giả sử UOVERLAP được gỡ quyền đọc 2000 không cần thiết. Chưa kết luận xong ở bước lưu role. Cần ghi nhận thay đổi có hiệu lực, mở phiên kiểm thử phù hợp và chạy lại:

- Ca dương công ty 1000: vẫn 180, năm dòng.
- Ca âm công ty 2000: không trả T06–T09.
- Điều hướng chứng từ và export: không mở rộng phạm vi.
- U2000/UGROUP: các quyền đã được phê duyệt vẫn hoạt động nếu thay đổi tác động tới role dùng chung.

Sau nâng cấp, thay đổi catalog, restriction hoặc nguồn query có thể làm thay đổi kết quả cần kiểm tra. SAP cung cấp hướng dẫn quản lý business role thay đổi sau nâng cấp cho Public Edition; dùng thông tin đó làm đầu vào rà soát và chọn ca hồi quy, không sao chép kết quả PASS từ release cũ. Xem [Managing Business Role Changes after Upgrade](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/managing-business-role-changes-after-upgrade_e68f44fc-6a4c-4b0c-8b34-f7c8c65f5368).

## Bài thực hành

Các bài tập độc lập sử dụng bộ dữ liệu mục 5. Nếu không có hệ thống thử, thực hiện phân tích trên giấy và ghi rõ chưa chạy runtime. Không ghi kết quả giả lập thành bằng chứng của tenant thật.

### Bài 1 — Tổng khớp nhưng quyền sai

U1000 nhận tổng `180`, xuất bảy dòng T01–T05 và T08–T09. Người kiểm thử đánh dấu PASS vì KPI khớp nguồn.

Yêu cầu: tính lại tổng, xác định lỗi trong kết luận, chỉ ra hai bằng chứng cần bổ sung và viết tiêu chí chạy lại. Sản phẩm nộp là một biên bản lỗi ngắn, không kèm dữ liệu thật ngoài phạm vi.

### Bài 2 — Role chồng lấn

UOVERLAP được yêu cầu chỉ đọc công ty 1000. Tài khoản được gán R_REV_1000 và R_REV_2000; runtime trả chín dòng, tổng 260. Một đề xuất là thêm variant mặc định lọc công ty 1000 và giữ nguyên role.

Yêu cầu: đánh giá đề xuất, mô tả thay đổi cần chủ quản quyền xem xét và chọn tối thiểu bốn ca hồi quy. Không giả định việc gán thêm một role “read-only 1000” sẽ tự phủ định quyền cũ.

### Bài 3 — Không có dữ liệu hay bị chặn?

UEMPTY mở được app, chọn kỳ 2026-11, không có dòng nào. UNONE cũng không thấy dữ liệu nhưng có lỗi khi mở app. Người báo cáo ghi cả hai là “quyền dữ liệu PASS”.

Yêu cầu: tách hai kết quả, liệt kê điều kiện để công nhận tập rỗng là hợp lệ và thiết kế một ca dương đối chứng. Sản phẩm nộp là hai hàng biên bản có trạng thái phù hợp, kèm điều chưa chứng minh được.

### Bài 4 — KPI và drill-down khác quyền

U1000 thấy tổng 180 và năm dòng đúng, nhưng mở T01 thì bị từ chối. Yêu cầu nghiệp vụ đã ký gồm cả xem chứng từ nguồn. Người quản trị đề xuất cấp quyền tập đoàn để giải quyết nhanh.

Yêu cầu: xác định phần nào đã đạt, phần nào chưa đạt; nêu thứ tự kiểm tra catalog/đường mở/quyền của app đích và phạm vi dữ liệu. Viết một đề nghị thay đổi tối thiểu để quản trị đánh giá, không tự liệt kê authorization object hay service chưa xác minh.

<details>
<summary>Gợi ý tự đối chiếu bài tập</summary>

**Bài 1:** `120 + 80 - 20 + 30 - 30 + 50 - 50 = 180`. Tổng khớp nhưng bảy dòng thay vì năm; T08/T09 thuộc công ty 2000, ngoài yêu cầu. Ca phải FAIL. Cần tập khóa và phạm vi công ty của các dòng, cùng tập role/query runtime liên quan để điều tra. Sau sửa phải chỉ còn T01–T05; tổng 180 và ca mở T06 vẫn bị chặn. Không chỉ kiểm tra lại tổng.

**Bài 2:** variant chỉ đổi lựa chọn mặc định, không thu hẹp quyền dữ liệu. Runtime đã chứng minh tài khoản rộng hơn yêu cầu. Chủ quản cần xem xét gỡ/thu hẹp nguồn quyền đọc 2000 mà không phá công việc đã phê duyệt khác. Hồi quy tối thiểu: đọc 1000, thử 2000, mở chứng từ trong/ngoài phạm vi, export nếu có. Kiểm tra thêm người dùng khác nếu sửa role dùng chung.

**Bài 3:** UEMPTY có thể PASS cho ca “có quyền 3000 nhưng snapshot rỗng” nếu xác minh danh tính, quyền hiệu lực, kỳ/bộ lọc và bộ nguồn không có dòng 3000. UNONE chỉ có thể PASS cho ca từ chối khởi chạy khi lỗi đúng theo thiết kế; chưa chứng minh cơ chế giới hạn dữ liệu trong app. Nếu lỗi kỹ thuật chưa phân loại, ghi BLOCKED/chưa kết luận. U1000 trả 180 và năm dòng là ca dương đối chứng trên cùng snapshot.

**Bài 4:** ca đọc KPI/chi tiết của app phân tích đạt nhưng luồng nghiệp vụ chưa đạt vì yêu cầu mở chứng từ thất bại. Kiểm tra đúng app đích và khóa truyền sang, nội dung/định tuyến, quyền khởi chạy rồi quyền dữ liệu đích. Đề nghị cấp đúng khả năng xem chứng từ công ty 1000 theo tài liệu app đã xác minh; không cấp phạm vi tập đoàn. Chạy lại T01 thành công và T06 bị chặn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tile xuất hiện chưa đủ để kết luận người dùng được xem đúng dữ liệu?
2. Có thể dùng bộ lọc công ty trên UI thay cho kiểm tra quyền dữ liệu không?
3. Tại sao phải kiểm tra cả số dòng và tập khóa khi tổng KPI đã khớp?
4. Khi một role hạn chế 1000 và role khác cấp thêm 2000 cùng liên quan, nên kỳ vọng role hạn chế tự thu hẹp mọi quyền không?
5. Có nên coi mọi kết quả rỗng hoặc mọi dòng trace thất bại là bằng chứng cần cấp thêm quyền không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Tile là bằng chứng về nội dung/bố cục ở một mức nhất định; quyền khởi chạy, chức năng và phạm vi dữ liệu còn phải kiểm chứng runtime.
2. Không. Người dùng có thể đổi lựa chọn hoặc truy cập qua đường hợp lệ khác; cơ chế bảo vệ phải hoạt động tại nơi kiểm tra quyền/dữ liệu của ứng dụng.
3. Các dòng ngoài quyền có thể triệt tiêu tổng. Trong bộ thử, T08/T09 cộng bằng 0 nhưng vẫn là hai dòng không được phép thấy.
4. Không. Phải kiểm tra toàn bộ tập quyền hiệu lực. Ca UOVERLAP cho thấy cần phát hiện việc mở rộng vượt yêu cầu và xử lý nguồn cấp quyền đó.
5. Không. Rỗng có thể do dữ liệu/bộ lọc/quyền; trace có thể chứa kiểm tra tùy chọn. Phải liên hệ quan sát với ca thử, yêu cầu và danh tính thực thi.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi đúng sản phẩm, release, hệ thống và danh tính thử.
- [ ] Đã phân biệt nhánh Public Edition với nhánh PFCG/ABAP phù hợp.
- [ ] Đã xác nhận app ID, nguồn phân tích và ứng dụng drill-down thực tế.
- [ ] Đã kiểm tra catalog/target mapping và space/page như các thành phần khác nhau.
- [ ] Đã ghi tập role thực tế, không chỉ role template hay tên role.
- [ ] Đã xét quyền đọc, hành động nghiệp vụ và value help liên quan.
- [ ] Đã kiểm tra role chồng lấn và phạm vi ngoài yêu cầu.
- [ ] Đã cố định snapshot, kỳ, đơn vị, variant và bộ lọc.
- [ ] Đã đối chiếu tổng, số dòng và tập khóa với nguồn trong phạm vi được phép.
- [ ] Đã có ca dương, ca âm và ca có quyền nhưng không có dữ liệu.
- [ ] Đã thử điều hướng và export theo yêu cầu, hoặc ghi N/A có lý do.
- [ ] Đã chạy lại sau thay đổi quyền và bàn giao bằng chứng với quyền xem phù hợp.

**Điểm cần nhớ:** nghiệm thu quyền của một KPI là nghiệm thu cả người dùng, đường ứng dụng và tập chứng từ được phép. Đừng dừng ở tile nhìn thấy hoặc tổng số khớp.

## Tài liệu tham khảo

Chọn phiên bản tương ứng với hệ thống đang kiểm thử. Một số trang SAP Help có bộ chọn sản phẩm/release; không mặc nhiên áp dụng phiên bản mặc định của đường dẫn cho tenant của bạn.

- [About Launchpad Content](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/c0cb377b1b694116bc469622b258d0f1.html?locale=en-US): vai trò của catalog, target mapping và nội dung launchpad.
- [Explaining SAP Fiori Authorization Model](https://learning.sap.com/courses/exploring-the-authorization-concept-for-sap-fiori-on-sap-s-4hana/explaining-sap-fiori-authorization-model): phân biệt nội dung giao diện, khởi chạy và quyền nghiệp vụ trong nhánh S/4HANA/ABAP.
- [Authorization Model – SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html): mô hình business role và các thành phần liên quan.
- [How to Define Authorizations Based on Restrictions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/c926d691d7144f7dba16f8e12ad81d28.html?locale=en-US&state=PRODUCTION&version=2608.500): hạn chế và rủi ro mở rộng quyền khi gán nhiều role.
- [Authorization Basics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6aa39f1ac05441e5a23f484f31e477e7/3461653ff5cc4cb1b13e578cadc412bb.html): access category và restriction trong Public Edition.
- [SAP Fiori Apps Reference Library – User Guide](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/5a8c8240cd43410ea3e3ea6cb901dab7.html): tra cứu thông tin triển khai của ứng dụng chuẩn.
- [Assign Business Catalogs to Roles](https://help.sap.com/docs/PRODUCT_ID/a7b390faab1140c087b8926571e942b7/1fb206d06c074c068edf1418cf301899.html): gán catalog và authorization defaults trong nhánh PFCG tương ứng.
- [Access Control – ABAP Data Models](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): cơ chế kiểm soát đọc CDS và lưu ý không tự động kế thừa lên mọi lớp.
- [Troubleshooting Authorization Checks](https://learning.sap.com/courses/exploring-the-authorization-concept-for-sap-s-4hana-and-sap-business-suite/troubleshouting-authorization-checks): sử dụng công cụ phân tích quyền trên hệ thống ABAP được phép.
- [Managing Business Role Changes after Upgrade](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/managing-business-role-changes-after-upgrade_e68f44fc-6a4c-4b0c-8b34-f7c8c65f5368): đầu vào rà soát và kiểm thử hồi quy sau thay đổi phiên bản.

