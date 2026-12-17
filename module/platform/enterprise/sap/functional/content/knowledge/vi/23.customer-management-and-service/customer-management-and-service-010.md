# Giải thích khoản lỗ trên lệnh sửa chữa khi hóa đơn đã đúng nhưng doanh nghiệp chịu chi phí vật tư bảo hành

> **Chương:** Khách hàng và dịch vụ  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Tình huống thực hành:** **DV-07**, nhánh sửa chữa bảo hành **SC-07** cho khách hàng **KH-07**, thiết bị **TB-07**; đây là hồ sơ **tách biệt** với dự án **PS-07**.

## 1. Mục tiêu và câu hỏi nghiệp vụ

Học xong bài này, người học có thể:

1. Phân biệt **giá trị hóa đơn đúng** với **kết quả lãi/lỗ của lệnh sửa chữa**. Hóa đơn chỉ phản ánh phần khách hàng phải trả; còn lệnh phải tập hợp cả chi phí doanh nghiệp tự chịu.
2. Kiểm chứng điều kiện bảo hành bằng **thiết bị/số máy, phạm vi bảo hành và phê duyệt**, sau đó phân loại từng vật tư và giờ công thành **được thu tiền** hoặc **do doanh nghiệp chịu**.
3. Truy chuỗi hồ sơ **yêu cầu dịch vụ → kiểm tra bảo hành → phê duyệt báo giá/lệnh → xuất vật tư → xác nhận công → khách ký nhận → lập hóa đơn → FI/CO**.
4. Tính lại doanh thu, giá vốn vật tư, chi phí nhân công và lỗ của **SC-07**, giữ riêng khỏi doanh thu/chi phí của PS-07.
5. Chẩn đoán chênh lệch bằng chứng từ gốc, hạch toán MM–SD–FI/CO và báo cáo lợi nhuận lệnh; nhận diện chi phí bị thiếu, hạch toán trùng hoặc **khoản bồi hoàn từ hãng không tồn tại**.
6. Lập bảng nghiệm thu và bộ test gồm nhánh **đủ hai phê duyệt**, nhánh **khách chưa duyệt** và nhánh **hóa đơn đúng nhưng lệnh lỗ**.

**Vấn đề cốt lõi:** một khách hàng được bảo hành vật tư theo quyền lợi đã xác minh thì vật tư đó **không được tính tiền khách**, nhưng việc xuất và tiêu hao vật tư vẫn tạo **chi phí thực tế**. Khi tổng chi phí thực hiện vượt số tiền có quyền thu, lệnh sửa chữa có thể lỗ dù hóa đơn hoàn toàn chính xác. Đây không nhất thiết là lỗi billing; lỗi có thể nằm ở **cách diễn giải kết quả**, **bỏ sót chi phí** hoặc **sai kỳ/đối tượng tập hợp chi phí**.

**Giới hạn:** số liệu và quy tắc trong bài là của nhánh thực hành SC-07, đơn vị **đồng Việt Nam (VND)**, bỏ qua thuế theo quy ước tình huống. Không tự đưa hợp đồng HD-07, giờ tư vấn, WBS, nghiệm thu dự án PS-07, khoản thu từ hãng hoặc số liệu của nhánh khác vào phép tính. Những tài khoản và ứng dụng SAP được nêu chỉ là cách kiểm chứng theo **solution và cấu hình thực tế**, không mặc định mọi hệ thống đều có cùng loại order, t-code hoặc cơ chế revenue recognition.

## 2. Đề bài SC-07: đúng đối tượng, thời gian và điều kiện

### 2.1. Hồ sơ và chuỗi sự kiện

| Dữ kiện | Giá trị/điều kiện đã giao |
|---|---|
| Hồ sơ dịch vụ | **SC-07** |
| Khách hàng | **KH-07** |
| Thiết bị cần sửa | **TB-07**, phải kiểm tra quyền bảo hành theo **số máy** |
| Ngày | **14/07/2026** |
| Tiếp nhận yêu cầu | **08:00** |
| Điều phối | **08:30** giao kỹ thuật viên **KTV-07** và giữ trước hai vật tư |
| Phê duyệt của dịch vụ | **Trưởng dịch vụ duyệt phần bảo hành** |
| Phê duyệt của khách | Khách duyệt báo giá **1.200.000 VND lúc 09:00** |
| Điều kiện phát hành lệnh | **Chỉ khi có cả hai xác nhận**: phê duyệt bảo hành và phê duyệt báo giá |
| Thực hiện tại hiện trường | **10:00–12:00**, **2 giờ công** |
| Xác nhận nghiệm thu | **12:10**, khách ký nhận **hai vật tư và hai giờ công** |
| Hóa đơn | Nhân viên dịch vụ lập **1.200.000 VND** cho phần khách phải trả |
| Khoản bồi hoàn từ hãng | **Không có** |
| Nhánh khách chưa duyệt | **Giữ lệnh chờ, không phát hành hóa đơn** |

**Không tự gán** số chứng từ SAP thực, ngày giờ tạo hóa đơn hay thời điểm bút toán FI vì tình huống không cung cấp. Khi thử trên hệ thống, các trường đó phải được ghi bằng số và thời gian **thực tế**. Việc giữ/đặt trước vật tư lúc 08:30 **không đồng nghĩa** đã xuất kho hoặc phát sinh chi phí tại thời điểm đó.

### 2.2. Phân loại vật tư và công sửa

| Hạng mục SC-07 | Giá vốn/chi phí doanh nghiệp | Số tiền thu của KH-07 | Quy tắc tính |
|---|---:|---:|---|
| **VT-1** — vật tư **trong bảo hành** | **600.000 VND** | **0 VND** | Doanh nghiệp tự chịu; khách không phải mua vật tư bảo hành |
| **VT-2** — vật tư **ngoài bảo hành** | **300.000 VND** | **500.000 VND** | Bán theo phần khách được báo giá và duyệt |
| **Công sửa tại hiện trường** | **200.000 VND/giờ × 2 giờ** | **350.000 VND/giờ × 2 giờ** | Ghi cả 2 giờ đã làm và được khách ký nhận |

Đối với SC-07, **VT-1 có giá vốn 600.000 VND nhưng không có dòng thu tiền tương ứng**. Không nhầm giá vốn của VT-2 là giá bán, và không tính giờ công theo giá bán để làm chi phí. Một đơn giá dùng cho **revenue**, một đơn giá dùng cho **actual cost**.

## 3. Vì sao hóa đơn đúng vẫn có thể lỗ?

### 3.1. Phép tính doanh thu — chỉ phần được thu từ khách

~~~text
Hóa đơn VT-1 bảo hành                       =           0 VND
Hóa đơn VT-2 ngoài bảo hành                 =     500.000 VND
Hóa đơn công sửa = 2 giờ × 350.000          =     700.000 VND
----------------------------------------------------------------
TỔNG GIÁ TRỊ HÓA ĐƠN ĐÚNG                  =   1.200.000 VND
~~~

Kết quả **1.200.000 VND** khớp báo giá được khách duyệt lúc 09:00. Hóa đơn đúng khi chỉ tính VT-2 và 2 giờ công; không đưa VT-1 vào số phải thu và không tự ghi thêm doanh thu dự kiến từ nhà sản xuất.

### 3.2. Phép tính chi phí — toàn bộ tài nguyên đã tiêu hao

~~~text
Giá vốn VT-1 (vật tư bảo hành)              =     600.000 VND
Giá vốn VT-2                                =     300.000 VND
Chi phí công sửa = 2 giờ × 200.000          =     400.000 VND
----------------------------------------------------------------
TỔNG CHI PHÍ SC-07                         =   1.300.000 VND
~~~

Chi phí VT-1 **vẫn phải được phản ánh đúng một lần** vào đối tượng chịu chi phí của lệnh hoặc cơ chế tập hợp/điều chuyển chi phí bảo hành đã được duyệt. Không thu tiền khách là **quy tắc billing**, không phải căn cứ để loại bỏ vật tư đã tiêu hao khỏi giá vốn/chi phí.

### 3.3. Lợi nhuận của lệnh

\[
\text{Kết quả SC-07}=\text{Doanh thu khách phải trả}-\text{Tổng chi phí thực hiện}
\]

\[
1.200.000-1.300.000=\boxed{-100.000\ \text{VND}}
\]

Như vậy **SC-07 lỗ 100.000 VND**, **không phải** vì lập hóa đơn thiếu, mà vì doanh nghiệp chịu 600.000 VND vật tư bảo hành mà không có bồi hoàn từ hãng.

Phân rã lãi/lỗ theo cấu phần giúp nhìn rõ:

| Hạng mục | Doanh thu | Chi phí | Lãi/lỗ đóng góp |
|---|---:|---:|---:|
| VT-1 bảo hành | 0 | 600.000 | **−600.000** |
| VT-2 ngoài bảo hành | 500.000 | 300.000 | **+200.000** |
| Công sửa 2 giờ | 700.000 | 400.000 | **+300.000** |
| **Tổng** | **1.200.000** | **1.300.000** | **−100.000 VND** |

Phần được bán cho khách tạo lãi gộp **500.000 VND** (**200.000 + 300.000**); chi phí bảo hành tự chịu **600.000 VND** làm kết quả ròng thành **−100.000 VND**. Nếu chỉ phân tích những dòng “billable”, báo cáo sẽ hiện **lãi 500.000 VND giả**, cao hơn kết quả đúng **600.000 VND**.

Trong bài này, “lãi/lỗ lệnh” là **thước đo kinh tế minh họa** dựa trên chi phí đã cho. Hệ thống thật có thể trình bày vật tư bảo hành vào **chi phí bảo hành**, **CO object**, **service order**, **profitability analysis** hoặc **G/L khác** theo thiết kế; muốn kết luận lãi/lỗ trên báo cáo nào phải xác định **phạm vi chi phí, settlement và revenue assignment** của báo cáo đó. Không tự cho rằng một bảng report có tên “Service Order Profit” luôn bao gồm cùng các cost component.

## 4. Tách ba quyết định: quyền bảo hành, phát hành lệnh và hóa đơn

### 4.1. Kiểm tra quyền bảo hành theo thiết bị/số máy

Nhân viên dịch vụ phải xác minh **KH-07 và TB-07** cùng định danh số máy đúng với hồ sơ, hiệu lực bảo hành, phạm vi lỗi/linh kiện và điều kiện loại trừ theo chính sách đã được phê duyệt. Kết luận cụ thể trong thực hành: **VT-1 được bảo hành**, còn **VT-2 ngoài bảo hành**.

Không suy rằng cả lệnh miễn phí chỉ vì có một vật tư được bảo hành; cũng không suy VT-1 phải thu tiền chỉ vì vật tư có giá vốn cao. **Giá trị tồn kho** và **quyền thu tiền khách** là hai chiều dữ liệu độc lập.

### 4.2. Ma trận điều kiện phát hành lệnh

| Trưởng dịch vụ duyệt bảo hành | Khách duyệt báo giá | Kết quả xử lý phù hợp với SC-07 |
|---|---|---|
| Chưa | Chưa | **Giữ lệnh chờ**; chưa được phát hành để làm và billing |
| Có | Chưa | **Giữ lệnh chờ**; thiếu xác nhận khách về 1.200.000 VND |
| Chưa | Có | **Giữ lệnh chờ**; thiếu quyết định VT-1 thuộc bảo hành |
| **Có** | **Có** | Đủ điều kiện **phát hành lệnh**, tiếp tục thực hiện và kiểm nghiệm thu |

Trong nhánh khách chưa duyệt, dù kỹ thuật viên và vật tư đã được điều phối, vẫn **không tạo hóa đơn cho khách**. Nếu có các nghiệp vụ quản lý vật tư đặt trước hoặc thông báo dịch vụ, vẫn phải phân biệt chúng với **goods issue thực sự** và với phát hành lệnh. Không “giải quyết” việc thiếu phê duyệt bằng cách lập hóa đơn trước rồi xin ký sau.

### 4.3. Điều kiện sau khi phát hành lệnh

Phê duyệt lệnh cho phép bắt đầu thực hiện theo quy trình nhưng **chưa phải bằng chứng có quyền lập hóa đơn 2 giờ và VT-2**. Cần thêm:

- Xác nhận kỹ thuật viên **KTV-07** đã làm **10:00–12:00**, thực tế đủ **2 giờ**.
- Chứng từ xuất/tiêu hao đúng **VT-1 và VT-2**, số máy **TB-07**, reference **SC-07**.
- Biên bản khách **ký nhận lúc 12:10** xác nhận **hai vật tư và hai giờ công**.
- Mức giá hóa đơn đối chiếu báo giá được khách duyệt: **VT-2 = 500.000**, **công = 2 × 350.000 = 700.000**, **VT-1 = 0**.

Chỉ khi đủ căn cứ theo quy trình mới lập billing thực tế. Tình huống cho biết có hóa đơn 1.200.000 VND nhưng **không cung cấp thời điểm xuất hóa đơn**, vì vậy báo cáo không được tự điền giờ bill như một dữ kiện nguồn.

## 5. Document flow cần truy trên SAP Functional

Các bước logic dưới đây có thể được thực hiện bằng **SAP Customer Service/PM**, **SAP S/4HANA Service**, quy trình **SD billing**, **MM inventory** và **FI/CO**, tùy giải pháp được kích hoạt. Không mặc nhiên một tenant có đầy đủ cùng loại service notification, service order, repair order hoặc cùng tính năng billing.

~~~mermaid
flowchart TD
    A[SC-07 yêu cầu sửa TB-07 của KH-07] --> B[Xác minh số máy và quyền bảo hành]
    B --> C[08:30 giao KTV-07 và giữ VT-1 VT-2]
    C --> D{Duyệt bảo hành và báo giá?}
    D -- Thiếu ít nhất một --> E[Giữ lệnh chờ; không billing]
    D -- Có cả hai --> F[Phát hành lệnh SC-07]
    F --> G[10:00-12:00 xuất/tiêu hao vật tư và xác nhận 2 giờ công]
    G --> H[12:10 khách ký nhận 2 vật tư và 2 giờ]
    H --> I[Lập billing VT-2 + công sửa = 1.200.000 VND]
    G --> J[MM / CO tập hợp VT-1 + VT-2 + labor = 1.300.000 VND]
    I --> K[FI xác nhận AR / doanh thu khi billing được post]
    J --> L[Đối chiếu cost object và settlement]
    K --> M[Đối chiếu doanh thu - chi phí = -100.000]
    L --> M
~~~

### 5.1. Bảng khóa chứng từ và mục tiêu kiểm tra

| Mốc | Đầu mối truy vết | Bằng chứng cần xác nhận | Không được suy từ riêng mốc này |
|---|---|---|---|
| Tiếp nhận | SC-07, KH-07, TB-07, **serial number/số máy** | Thời gian 08:00, trạng thái request, hồ sơ bảo hành | Có request không có nghĩa đã duyệt sửa |
| Điều phối | SC-07, KTV-07, yêu cầu giữ VT-1/VT-2 | Thời gian 08:30, phân công và reservation/availability | **Reservation không tự là goods issue** hoặc cost thực tế |
| Phê duyệt | Trưởng dịch vụ và khách, version báo giá | Duyệt bảo hành và **1.200.000 VND lúc 09:00** được KH duyệt | Khách duyệt báo giá không thay quyết định bảo hành |
| Phát hành order | Service/repair order tham chiếu SC-07 | Status released sau cả hai duyệt; user/timestamp | Released không phải là đã hoàn thành hay đã bill |
| Vật tư | VT-1, VT-2, material/stock documents | Quantity thực tế, giá vốn **600.000 + 300.000**, GI/return/reversal và đúng cost object | Không có dòng billing VT-1 **không** nghĩa là không phát sinh cost |
| Giờ công | KTV-07, xác nhận labor/time | **2 giờ × 200.000 = 400.000 VND** actual cost | Giờ đã phân công không luôn là giờ thực làm |
| Nghiệm thu | Biên bản khách ký **12:10** | Hai vật tư, hai giờ công, khách KH-07 | Có biên bản không tự chứng minh FI billing đã post |
| Billing | Hóa đơn khách KH-07 | VT-2 500.000, labor 700.000, tổng **1.200.000 VND**, VT-1 không thu | Có số hóa đơn không đủ xác nhận đã chuyển accounting |
| FI/CO & phân tích | FI document, cost line items, service order/result report | Revenue, AR và **actual cost 1.300.000**, kỳ, sign, settlement/receiver | Báo cáo “lệnh lỗ” chưa giải thích được nguyên nhân nếu thiếu drill-down |

**Khóa truy vết tối thiểu** cho hệ thống thực: SC-07 hoặc ID service order tương ứng, KH-07, TB-07/số máy, material document + item/year, labor confirmation, billing document + item, FI document + company code/fiscal year và CO cost object. Các số chứng từ SAP **không được giả lập** rồi ghi như evidence đã post.

### 5.2. Luồng FI/CO và nguyên tắc không đếm trùng

Một mô hình tài chính minh họa có thể có:

1. **Xuất vật tư:** inventory giảm khi material movement được post, và chi phí phát sinh được đưa vào service order/cost object hoặc tài khoản phù hợp theo account determination; có thể qua bút toán/đối tượng trung gian.
2. **Xác nhận lao động:** actual labor cost **400.000 VND** được tập hợp qua time confirmation/activity allocation/costing theo giải pháp, không nhất thiết là cùng một loại FI journal trong mọi tenant.
3. **Billing:** invoice **1.200.000 VND** cho khách; nếu luồng billing đã chuyển FI, kiểm AR/revenue theo account determination và điều kiện ghi nhận áp dụng.
4. **Settlement/closing:** chuyển hoặc phân bổ costs từ service order tới đối tượng nhận, expense/CO-PA hay khoản liên quan **theo quy tắc cấu hình**, sau đó đối chiếu trạng thái và khoản còn mở.

**Lưu ý:** nếu báo cáo profitability đã lấy actual cost trực tiếp từ service order, không cộng **lần nữa** bút toán settlement như một chi phí thứ hai. Settlement có thể **chuyển nơi chịu chi phí** hoặc tái phân bổ, không nhất thiết tạo thêm một tài nguyên đã tiêu hao. Phân biệt **cost collector**, **G/L presentation**, **profitability segment** và thời điểm post trước khi tính tổng.

Không có khoản bồi hoàn từ hãng trong SC-07. Vì vậy **không ghi doanh thu/phải thu giả định từ hãng**, không ghi offset expense từ manufacturer claim và không giảm chi phí VT-1 trong phân tích chỉ để biến kết quả thành dương.

## 6. Phương pháp đối chiếu doanh thu – chi phí – trạng thái

### 6.1. Khóa đúng scope trước khi tính

Chọn đúng **hồ sơ SC-07** và thiết bị **TB-07**; nếu solution dùng order ID khác, phải lưu quan hệ reference. Chỉ lấy vật tư và labor của SC-07, theo **ngày hạch toán/kỳ phù hợp**, không cộng chứng từ của dự án PS-07 hoặc lệnh sửa chữa khác. Lưu:

- Source system/client, company code, plant hoặc service organization tùy thiết kế.
- Mã khách, thiết bị/số máy, order/notification, material, đơn vị tính, loại chi phí, cost object.
- Billing amount, trạng thái accounting transfer, FI/CO journals, posting date, currency.
- Quantity thực xuất, giờ thực nhận, cost rates và dấu đảo/return.
- Thời điểm trích báo cáo, filter và loại report (order cost, result analysis hay P&L).

Trong hệ thống thực cần phân biệt **đơn giá chuẩn, moving average, actual cost**, chi phí vật tư từ material movement, labor cost allocation và overhead nếu có. Ở ví dụ SC-07, đề bài **đã ấn định** giá vốn/chi phí cần tính nên không tự thêm overhead hay thuế.

### 6.2. Đối chiếu hóa đơn đúng giá

Đi từ báo giá được khách duyệt **1.200.000** và biên bản nghiệm thu **hai vật tư, 2 giờ** đến invoice:

\[
\text{Invoice}_{KH-07}=0_{\mathrm{VT1}}+500.000_{\mathrm{VT2}}+
(2\times 350.000)_{\mathrm{labor}}=1.200.000\ \text{VND}
\]

Kiểm hóa đơn có **đúng đối tượng KH-07**, đúng reference SC-07 và không có dòng thu của VT-1. Nếu hóa đơn đã tạo nhưng còn **not transferred to accounting**, cần xử lý trạng thái FI riêng; không gọi “đã ghi doanh thu” chỉ vì billing header tồn tại. Trên bài, **giá trị billing đúng = 1.200.000**, còn chứng từ FI thực tế là bằng chứng phải thu trong quá trình kiểm thử hệ thống.

### 6.3. Đối chiếu tổng cost trên order/cost object

| Cost component | Giá trị phải xuất hiện đúng một lần | Nguồn bằng chứng chức năng |
|---|---:|---|
| Warranty material VT-1 | **600.000 VND** | Material issue/valuation, cost assignment đúng SC-07 |
| Non-warranty material VT-2 | **300.000 VND** | Material issue/valuation, đúng cost object |
| Labor 2 giờ | **400.000 VND** | Time confirmation và labor/activity cost |
| **Tổng actual cost** | **1.300.000 VND** | Cost line items/report theo đúng scope và kỳ |

Cần nhận diện cả **cost component** và **đối tượng nhận cuối**. Nếu chi phí VT-1 được ghi vào một tài khoản chi phí bảo hành ngoài service order theo cấu hình, báo cáo service order đơn thuần có thể chưa phản ánh toàn bộ lỗ; phải dùng **báo cáo tổng hợp có mapping được duyệt** để đủ 1.300.000 VND. Không tự sửa journal để ép cùng một kiểu trình bày; xác định bản chất và yêu cầu của báo cáo được nghiệm thu.

### 6.4. Kiểm toán dấu và đối ứng

Khi có reverse vật tư, return, sửa timesheet hoặc credit memo, tính **giá trị thuần có dấu** trên đúng chứng từ gốc và chứng từ điều chỉnh. Trong dữ liệu SC-07 **không có reversal hay bồi hoàn hãng** được nêu; không tự bịa thêm để cân báo cáo.

Chứng từ còn **parked/not posted** không được cộng như actual FI cost hay revenue đã hạch toán. Các hoạt động chỉ **reserved/planned** cũng không thay thế actual goods issue/time confirmation. Phải phân biệt **planned cost, commitment, actual cost, billing value, payment/clearing** và settlement.

## 7. Bảng chẩn đoán nếu báo cáo không ra lỗ 100.000 VND

| Dấu hiệu / số báo cáo | Sai lệch từ đúng | Kiểm tra đầu tiên | Cách xử lý theo quyền |
|---|---:|---|---|
| Báo cáo lãi **+500.000 VND** vì không ghi VT-1 | Lãi bị **cao hơn 600.000** | VT-1 đã GI chưa? Giá vốn 600.000 đi vào cost object nào? | Kiểm material document, account/CO assignment, settlement và filter báo cáo |
| Báo cáo lãi **+300.000 VND** vì thiếu cost labor | Lãi bị **cao hơn 400.000** | Có xác nhận **2 giờ** và cost rate 200.000/giờ chưa? | Kiểm labor confirmation/activity allocation/cost posting |
| Báo cáo lãi **+200.000 VND** vì thiếu cost VT-2 | Lãi bị **cao hơn 300.000** | Có GI VT-2 300.000 VND vào đúng SC-07 chưa? | Kiểm movement, valuation và đúng order |
| Hóa đơn **1.800.000 VND** do thu VT-1 theo giá vốn | Billing cao hơn **600.000** và sai quyền bảo hành | Invoice có dòng VT-1 không? | Sửa billing/credit theo quy trình; không dùng điều chỉnh này làm đáp án đúng |
| Báo cáo lỗ **−700.000 VND** vì VT-1 bị tính hai lần | Cost cao hơn **600.000** | Có cost trùng từ GI và settlement/report join không? | Truy document/reference, phân biệt transfer với cost phát sinh; không hạch toán thủ công trùng |
| Có **receivable từ hãng** dù chưa có claim hợp lệ | Revenue/offset giả | Bài xác nhận không bồi hoàn; nguồn claim ở đâu? | Loại bỏ giả định trong mô hình, xử lý chứng từ sai nếu đã phát sinh theo quy trình |
| Billing 1.200.000 nhưng FI chưa nhận | Có billing nhưng chưa có FI revenue | Billing accounting status, log, kỳ, G/L determination | Chuyển accounting hợp lệ và đối chiếu FI, không xuất hóa đơn trùng |
| Report chỉ hiện VT-2 + công, còn VT-1 ở cost center khác | Phạm vi cost bị thiếu | Cost object, G/L, cost element, settlement receiver, filter | Xác định scope và mapping có phê duyệt; không kết luận chi phí không tồn tại |
| Lệnh còn trạng thái chờ nhưng xuất hóa đơn | Vi phạm gate nghiệp vụ | Phê duyệt bảo hành và khách, ngày/giờ phát hành | Chặn/điều chỉnh theo quyền, rà soát controls và audit trail |
| Lệnh được tính cùng kết quả dự án PS-07 | Sai phạm vi | Project/WBS vs service order SC-07 reference | Tách báo cáo, cost object, nguồn chứng từ và kỳ |

**Tư duy root cause:** khi nhìn thấy báo cáo lãi **+500.000**, số này bằng doanh thu **1.200.000** trừ chỉ cost VT-2 và labor **700.000**, nên điểm điều tra đầu tiên là **600.000 VT-1 bảo hành bị thiếu khỏi phạm vi cost**. Không vội tăng billing thêm 600.000 hoặc ghi công nợ hãng để “đưa báo cáo về lãi” khi hợp đồng bảo hành không cho phép.

## 8. Kiểm tra hệ thống theo từng bước

### Bước 1 — Xác minh nghiệp vụ dịch vụ

Từ **SC-07**, mở hồ sơ khách hàng và thiết bị **TB-07 theo số máy**. Kiểm coverage của **VT-1**, lý do VT-2 ngoài bảo hành, vai trò trưởng dịch vụ và người phê duyệt của khách. Lưu evidence phê duyệt và báo giá 1.200.000 VND.

### Bước 2 — Kiểm soát thời gian và phát hành

Xác nhận **08:00** tiếp nhận, **08:30** phân công KTV-07 và giữ hai vật tư, khách duyệt báo giá lúc **09:00**, trưởng dịch vụ duyệt bảo hành trước release. Xem trạng thái service order trước/sau hai approvals. Nếu **thiếu khách duyệt**, yêu cầu hệ thống/quy trình **giữ lệnh chờ và không billing**.

### Bước 3 — Kiểm xuất vật tư và cost

Truy material documents thực tế liên kết SC-07, kiểm số lượng, material, batch nếu có, posting date và giá trị:

- **VT-1 = 600.000 VND** trên phần doanh nghiệp chịu.
- **VT-2 = 300.000 VND** trên phần vật tư bán cho khách.

Hàng **đặt trước** không tự là hàng **đã tiêu hao**. Nếu xuất vật tư theo nhiều lần hoặc có return/reversal, lấy số thuần theo chứng từ đã post. Khi kết thúc, xác minh khách ký nhận cả hai vật tư.

### Bước 4 — Kiểm giờ công

Đối chiếu lịch thực hiện **10:00–12:00** và khách ký nhận **12:10** với labor/time confirmation. Kết quả mong đợi **2 giờ thực làm**, cost **2 × 200.000 = 400.000 VND**. Không tính chi phí 2 giờ từ báo giá 350.000/giờ; đó là **giá thu khách**, không phải **cost rate**.

### Bước 5 — Kiểm billing

Đọc invoice item lines và mapping:

- Dòng **VT-2 = 500.000 VND**.
- Dòng **labor 2 giờ = 700.000 VND**.
- **Không thu** dòng VT-1.

Tổng đúng **1.200.000 VND**. Kiểm accounting transfer/status, FI document và tham chiếu dịch vụ, nếu solution dùng SD/service billing. Không giả định invoice phát hành đúng một giờ cụ thể vì bối cảnh chỉ cho ngày và căn cứ nghiệp vụ.

### Bước 6 — Đối chiếu order profitability và FI/CO

Kết nối thực tế giữa inventory postings, labor costs, billing, FI journal và đối tượng CO. Xác minh **1.300.000 VND** là **actual costs đã thu đủ một lần** và doanh thu từ KH-07 là **1.200.000 VND** theo phạm vi báo cáo. Kết luận **lỗ 100.000 VND** với phần bảo hành được doanh nghiệp chịu; lưu hướng settlement nếu báo cáo yêu cầu.

### Bước 7 — Kiểm soát phê duyệt/đóng lệnh

Trước khi đóng trường hợp kiểm thử: tài liệu phê duyệt đầy đủ, khách nghiệm thu, không có billing sai quyền bảo hành, cost không trùng/thiếu, không có khoản phải thu hãng không tồn tại, và báo cáo lỗ được process owner xác nhận. Quy tắc kỹ thuật “order closed” không tự chứng minh công nợ khách đã thu xong; khoản open AR nếu có phải được theo dõi theo FI.

### Tham chiếu giao diện

Trong SAP GUI truyền thống, tùy giải pháp có thể dùng **IW53** để hiển thị service/maintenance notification, **IW33** để hiển thị order phù hợp; **MIGO** hoặc ứng dụng Material Documents để xem xuất kho; **VF03** hoặc ứng dụng billing tương ứng để xem hóa đơn; **FB03**/Journal Entry apps để xem FI. Một số hệ thống sử dụng **SAP S/4HANA Service** với ứng dụng *Manage Service Orders* và mô hình xử lý khác. Danh sách này **không phải** lệnh thao tác bắt buộc hoặc khẳng định mọi chức năng đều được bật; đối chiếu theo actual process/document flow và quyền trong hệ thống.

## 9. Bộ kiểm thử nghiệm thu SC-07

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| **S01 — Định danh thiết bị** | SC-07, KH-07, TB-07/số máy | Đúng thiết bị và khách, đủ nguồn xác minh warranty entitlement |
| **S02 — Phân loại bảo hành** | Kiểm VT-1, VT-2 | VT-1 được bảo hành, VT-2 ngoài bảo hành, có bằng chứng quyết định |
| **S03 — Điều phối** | 14/07 08:30 giao KTV-07, giữ VT-1 và VT-2 | Reservation/điều phối được ghi, không tự coi là actual GI |
| **S04 — Thiếu duyệt của khách** | Có trưởng dịch vụ duyệt nhưng KH-07 chưa đồng ý báo giá | Lệnh **chờ**, **không phát hành hóa đơn** |
| **S05 — Thiếu duyệt bảo hành** | KH-07 duyệt 1.200.000 nhưng chưa có duyệt trưởng dịch vụ | Lệnh **chờ**, không coi khách duyệt thay warranty approval |
| **S06 — Đủ hai duyệt** | Phê duyệt bảo hành + duyệt báo giá lúc 09:00 | Được phát hành order sau khi đủ approvals, lưu user/timestamp |
| **S07 — Công thực tế** | KTV-07 làm 10:00–12:00 | 2 giờ, cost labor **400.000**, billable labor **700.000** |
| **S08 — Vật tư** | Dùng VT-1 và VT-2 | Actual cost **600.000 + 300.000** và đúng SC-07 |
| **S09 — Khách nghiệm thu** | 14/07 12:10 | Ký nhận **hai vật tư và 2 giờ công** |
| **S10 — Hóa đơn** | Billing theo báo giá và nghiệm thu | **1.200.000 VND**: VT-2 500.000, công 700.000, VT-1 0 |
| **S11 — Hãng không bồi hoàn** | Kiểm revenue/claim | **0 VND** bồi hoàn từ hãng, không phát sinh claim không có căn cứ |
| **S12 — Chi phí đầy đủ** | Đối chiếu material + labor + cost object | Actual cost tổng **1.300.000 VND**, không thiếu/nhân dòng |
| **S13 — Lãi/lỗ** | Revenue − cost | **−100.000 VND**, giải thích được warranty cost 600.000 |
| **S14 — Kế toán** | Invoice/CO costs đã post theo giải pháp | Reference, kỳ, account/CO assignment đúng; không đếm settlement hai lần |
| **S15 — Lỗi mô phỏng thiếu VT-1** | Báo cáo chỉ nhận VT-2 + labor | Phát hiện lãi giả **+500.000 VND**, thiếu 600.000 actual warranty cost |
| **S16 — Độc lập PS-07** | Truy báo cáo kết quả SC-07 | Không cộng doanh thu, chi phí hoặc WBS của dự án PS-07 |

Với test âm, **PASS** có nghĩa là hệ thống/quy trình **chặn đúng hoặc phát hiện đúng lỗi**, không phải cưỡng bức hồ sơ sai trở thành hợp lệ. Test nghiệp vụ cần lưu precondition, expected, actual, chứng từ, người thực hiện, thời điểm và mã defect nếu có.

## 10. Mẫu biên bản phân tích lỗ lệnh sửa chữa

~~~text
Hồ sơ:                SC-07
Khách hàng / thiết bị: KH-07 / TB-07 (xác minh số máy)
Ngày nghiệp vụ:       14/07/2026
KTV:                  KTV-07
Approvals:            warranty approval + quote 1.200.000 lúc 09:00
Thực hiện:            10:00-12:00; ký nhận 12:10

Revenue:
  VT-1 bảo hành       0 VND
  VT-2               500.000 VND
  Labor 2 x 350.000  700.000 VND
  Tổng billing       1.200.000 VND

Actual cost:
  VT-1               600.000 VND
  VT-2               300.000 VND
  Labor 2 x 200.000  400.000 VND
  Tổng cost          1.300.000 VND

Kết quả:              -100.000 VND (lỗ)
Nhà sản xuất bồi hoàn: 0 VND
Cost explanation:      billable margin +500.000 - warranty cost 600.000

SAP references:
  Service/repair order: <ID thực tế tham chiếu SC-07>
  Warranty approval:   <document/workflow/time>
  Customer acceptance: <biên bản ký>
  Material issues:     <material docs, item, amount>
  Labor confirmations: <time record và CO cost>
  Billing document:    <ID, accounting status, FI ref>
  CO/settlement:       <actual costs/receiver và status>

Kết luận nghiệp vụ:    Invoice đúng / Cost đầy đủ / Lỗ giải thích được
Phân quyền xác nhận:   Service lead + Finance/CO + business owner
Kết quả kiểm chứng:    PASS / EXCEPTION
Người kiểm, thời điểm: <tên/giờ và môi trường>
~~~

Mẫu trên là **biểu mẫu đối chiếu**, không phải tuyên bố rằng các chứng từ SAP ID đã tồn tại. Khi nghiệm thu hệ thống, phải điền bằng reference thực, trạng thái và ngày hạch toán; không chỉ dựa vào phép tính trên đề.

## 11. Những nhận định sai cần tránh

1. **“Hóa đơn đúng nên không thể lỗ.”** Sai: invoice chỉ phản ánh số khách phải trả, trong khi doanh nghiệp còn chịu chi phí bảo hành.
2. **“VT-1 miễn phí nên cost bằng 0.”** Sai: VT-1 có cost thực tế **600.000 VND**; giá bán cho khách mới bằng 0.
3. **“Lệnh lỗ vì nhân viên quên xuất hóa đơn VT-1.”** Không có căn cứ: VT-1 thuộc bảo hành và **không được thu khách**.
4. **“Hãng sẽ hoàn 600.000 VND.”** Trái dữ kiện: SC-07 **không có khoản bồi hoàn từ hãng**.
5. **“Giờ công 2 × 350.000 là chi phí.”** Sai: **350.000/giờ** là giá thu; cost là **200.000/giờ**.
6. **“Chỉ kiểm billed items đủ để xác nhận cost.”** Sai: vật tư bảo hành vẫn tiêu hao và phải được phản ánh theo cost object.
7. **“Đặt trước vật tư lúc 08:30 đã làm tăng cost.”** Không nhất thiết: reservation và goods issue là hai bước khác nhau.
8. **“Có đủ báo giá, không cần trưởng dịch vụ duyệt bảo hành.”** Sai: phải có **cả hai phê duyệt** trước phát hành lệnh.
9. **“Khách chưa duyệt nhưng có thể lập invoice để giữ doanh thu.”** Sai theo nhánh thực hành: lệnh chờ, không bill.
10. **“Đã tạo invoice tức FI đã post.”** Sai: kiểm accounting transfer/status và journal thực.
11. **“Đã settlement thì cộng toàn bộ cost lần thứ hai.”** Sai: settlement có thể tái phân bổ cùng chi phí, không phải phát sinh tài nguyên mới.
12. **“Dùng số liệu PS-07 để bù lỗ SC-07.”** Sai: hai nhánh thực hành **độc lập**, có object và nghiệp vụ khác nhau.

## 12. Tự kiểm tra

**Câu 1.** VT-1 bảo hành có giá vốn 600.000 VND. KH-07 phải trả bao nhiêu cho VT-1 theo SC-07?

**Câu 2.** KH-07 được thu VT-2 500.000 VND và 2 giờ công với đơn giá 350.000 VND/giờ. Tổng invoice đúng là bao nhiêu?

**Câu 3.** Tổng actual cost của hai vật tư và 2 giờ công là bao nhiêu, nếu chi phí labor là 200.000 VND/giờ?

**Câu 4.** Hóa đơn đúng 1.200.000 VND, actual cost đúng 1.300.000 VND; lãi hay lỗ bao nhiêu? Vì sao?

**Câu 5.** Nếu báo cáo chỉ thấy chi phí VT-2 300.000 VND và labor 400.000 VND, nó sẽ báo lãi/lỗ bao nhiêu, lệch với kết quả thật bao nhiêu?

**Câu 6.** Tại 08:30 đã giữ hai vật tư nhưng khách chưa duyệt báo giá. Có được phát hành lệnh và hóa đơn không?

**Câu 7.** Tại 12:10 khách ký nhận hai vật tư và 2 giờ công. Từ đó có thể tự kết luận doanh thu và toàn bộ cost đã FI/CO-post đúng kỳ không?

**Câu 8.** Khi kết quả service order report khác −100.000 VND, cần truy những loại chứng từ và trạng thái nào trước khi sửa billing?

### Gợi ý tự đối chiếu

1. **0 VND.** Đây là vật tư bảo hành được doanh nghiệp chịu chi phí, không thu khách.
2. **1.200.000 VND** = 500.000 + 2 × 350.000.
3. **1.300.000 VND** = 600.000 + 300.000 + 2 × 200.000.
4. **Lỗ 100.000 VND**: lãi từ VT-2 và công là 500.000 nhưng chi phí VT-1 bảo hành 600.000 làm kết quả ròng âm; không có bồi hoàn hãng.
5. Lãi giả **+500.000 VND** (= 1.200.000 − 700.000), cao hơn kết quả đúng **600.000 VND** vì thiếu VT-1.
6. **Không.** Giữ lệnh chờ, không billing đến khi đủ phê duyệt bảo hành và báo giá.
7. **Không.** Biên bản nghiệm thu chứng minh khối lượng khách nhận; cần thêm material documents, labor cost, billing accounting status và FI/CO references.
8. Kiểm **coverage theo TB-07/số máy, hai approvals, xuất VT-1/VT-2, xác nhận công, biên bản ký, invoice lines, FI accounting transfer, cost object/settlement, posting date, reversal và báo cáo theo scope SC-07**.

**Kết luận thực hành:** lỗ của SC-07 **không chứng minh hóa đơn sai**. Theo dữ kiện đã cho, doanh nghiệp thu **1.200.000 VND** đúng cho VT-2 và hai giờ công; đồng thời chịu **1.300.000 VND** chi phí gồm cả **600.000 VND vật tư bảo hành không được bồi hoàn**. Kết quả đúng là **−100.000 VND**. SAP Functional cần kiểm cả **quyền bảo hành, phê duyệt, vật tư, giờ công, hóa đơn và luồng FI/CO**; chỉ đóng ngoại lệ khi chứng từ thực tế và phép đối chiếu phù hợp.
