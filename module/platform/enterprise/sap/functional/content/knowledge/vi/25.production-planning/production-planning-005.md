# Chọn BOM, routing hoặc production version đúng hiệu lực

## 1. Mục tiêu và bối cảnh

Trong **Hoạch định sản xuất (Production Planning – PP)**, quyết định *sản xuất cái gì, từ nguyên liệu nào và trên quy trình nào* thường dựa vào ba nhóm dữ liệu chủ có liên hệ chặt chẽ:

- **Bill of Materials (BOM):** cấu trúc và định mức thành phần của thành phẩm/bán thành phẩm.
- **Routing:** các công đoạn, nguồn lực và thời gian chuẩn để sản xuất một vật liệu.
- **Production version (phiên bản sản xuất):** liên kết một phương án BOM với một routing hoặc master recipe, kèm điều kiện hiệu lực và cỡ lô.

Trong vai trò **SAP_FUNCTIONAL**, người phân tích phải cấu hình và kiểm chứng lựa chọn này để nhu cầu MRP, lệnh sản xuất, tiêu hao vật tư, tính giá thành và bút toán kế toán không sử dụng dữ liệu sai kỳ. Chủ đề liên quan trực tiếp tới việc đối chiếu dữ liệu chủ với planned order, production order, goods movement và kết quả FI/CO.

Sau khi học, người đọc có thể:

1. Phân biệt các khái niệm **BOM usage, alternative BOM, routing group/group counter, production version**.
2. Xác định chính xác **ngày tham chiếu, nhà máy, số lượng, đơn vị tính, trạng thái** và điều kiện chọn cho từng đối tượng.
3. Chẩn đoán trường hợp production version tồn tại nhưng BOM/routing bên trong không còn phù hợp.
4. Kiểm thử ảnh hưởng của lựa chọn đến MRP, production order, nhu cầu linh kiện, công đoạn và tính giá thành.
5. Truy vết sai lệch giữa định mức dự kiến, tiêu hao thực tế và chứng từ MM/FI/CO.

**Phạm vi áp dụng:** Bài dùng mô hình SAP PP trong SAP ERP/SAP S/4HANA làm khung kiến thức. Tên ứng dụng, cách xác định production version, lựa chọn BOM/routing, dữ liệu bắt buộc và khả năng chọn thủ công phụ thuộc **phiên bản, loại lệnh, cấu hình và giải pháp** (discrete manufacturing, repetitive manufacturing hoặc process manufacturing). Các mã và số liệu bên dưới là **dữ liệu đào tạo giả lập**, không phải mã cấu hình mặc định.

## 2. Hiểu đúng ba lớp lựa chọn

| Đối tượng | Nhiệm vụ chính | Dữ liệu nhận dạng thường cần xem | Giới hạn hiệu lực cần kiểm tra |
|---|---|---|---|
| **Material BOM** | Xác định loại và lượng thành phần cần cho một vật liệu được sản xuất | Thành phẩm, plant, BOM usage, alternative BOM, base quantity, component item | Ngày hiệu lực, trạng thái, quy tắc chọn alternative, số lượng/cỡ lô nếu áp dụng, hiệu lực từng component, engineering change |
| **Routing** | Xác định trình tự công đoạn và thông số thực hiện | Material assignment, plant, task list type, group, group counter, operation, work center | Ngày hiệu lực, usage, trạng thái, lot-size interval, thay đổi engineering change |
| **Production version (PV)** | Gắn một phương án sản xuất cụ thể với BOM và routing/master recipe | Material, plant, production version ID, BOM usage/alternative, task list group/counter hoặc recipe | Valid-from/valid-to, lot-size from/to, trạng thái khóa/khả dụng và tính nhất quán của liên kết |

Ví dụ, vật liệu **FG-100** có hai cách chế tạo: phương án dùng hai nguyên liệu riêng hoặc một cụm lắp ráp mua sẵn. Hai phương án có thể cần routing khác nhau. Khi yêu cầu sản xuất 400 chiếc và 800 chiếc, doanh nghiệp muốn hệ thống chọn hai phương án khác nhau theo cỡ lô. Production version là nơi có thể quản lý tập hợp phương án tương ứng trong những giải pháp PP hỗ trợ cơ chế này.

**Không đồng nhất ba khái niệm:**

- **BOM alternative** là biến thể cấu trúc thành phần; không tự xác định toàn bộ công đoạn.
- **Routing group counter** là biến thể định tuyến/công đoạn; không tự quyết định BOM.
- **Production version** là một lựa chọn ở cấp vật liệu/plant để phối hợp **một tổ hợp** BOM–routing/master recipe theo điều kiện sử dụng.

Với **process manufacturing (PP-PI)**, dữ liệu công nghệ có thể là **master recipe** thay cho routing sản xuất rời rạc; nguyên tắc xác minh liên kết và hiệu lực vẫn tương tự, nhưng các đối tượng và màn hình thao tác khác nhau.

## 3. Các biến số quyết định “đúng hiệu lực”

### 3.1. Ngày tham chiếu là ngày nào?

Đừng chỉ hỏi “BOM còn hạn không?”. Trước tiên cần biết **hệ thống dùng ngày nào để lựa chọn hoặc bung BOM** trong thao tác đang kiểm tra.

| Ngữ cảnh | Ngày cần xác định | Hậu quả nếu chọn sai |
|---|---|---|
| MRP tạo hoặc cập nhật planned order | Ngày dùng để xác định PV/BOM theo logic MRP và cấu hình | MRP sinh nhu cầu thành phần theo phiên bản không mong muốn |
| Tạo/chuyển đổi production order | Ngày lựa chọn dữ liệu chủ hoặc **BOM explosion date** theo tham số lệnh | Production order nhận component/routing của kỳ khác |
| Kiểm tra BOM trực tiếp | **Explosion date/key date** được nhập khi xem hoặc bung BOM | Nhìn thấy component hết hạn hoặc chưa đến ngày hiệu lực |
| Đọc routing | Key date dùng khi xem/select task list | Nhận công đoạn đã bị thay thế hoặc chưa hiệu lực |
| Engineering Change Management (ECM) | Ngày hiệu lực của thay đổi và change number liên quan | Không nhận ra rằng một component/operation đã thay đổi trong cùng BOM/routing |

Ví dụ một order được tạo ngày 28/06 nhưng kế hoạch sản xuất ngày 03/07: **ngày tạo chứng từ** và **ngày dùng để chọn BOM/routing** có thể khác nhau. Cần xem chính **ngày lựa chọn/explosion được ghi nhận trên order**; không suy luận từ thời điểm người dùng bấm tạo.

Trong hệ thống thực tế, tính lại ngày, reschedule hay thay đổi số lượng **không bảo đảm** BOM/routing trên một order đã tồn tại sẽ được cập nhật tự động. Phải kiểm tra chức năng đọc lại master data, mức độ thay đổi đã khóa và tác động lên vật tư/công đoạn.

### 3.2. Ma trận điều kiện

Một phương án có thể được xem là **ứng viên hợp lệ** khi đồng thời thỏa các điều kiện liên quan:

| Điều kiện | Cần kiểm tra cụ thể |
|---|---|
| **Material và plant** | PV/BOM/routing thuộc đúng thành phẩm và nhà máy sản xuất; kiểm tra material assignment của routing |
| **Ngày** | Ngày tham chiếu nằm trong kỳ hiệu lực của PV và các đối tượng liên kết; hiệu lực của BOM item/operation phải phù hợp |
| **Số lượng** | Lot size của order nằm trong khoảng của PV, BOM alternative/routing nếu áp dụng |
| **Đơn vị tính** | Số lượng phải được quy đổi đúng sang đơn vị dùng kiểm tra lot size và định mức |
| **BOM usage/application** | BOM được phép dùng cho mục đích sản xuất và loại lệnh trong cấu hình |
| **Trạng thái** | PV không bị khóa/loại khỏi lựa chọn, BOM và routing/recipe có trạng thái hợp lệ cho nghiệp vụ cần thực hiện |
| **Liên kết** | PV thực sự trỏ tới BOM usage/alternative và routing group/counter hoặc recipe hiện hữu, phù hợp |
| **Tính duy nhất** | Không có nhiều ứng viên chồng lấn gây lựa chọn khác ý định mà chưa có quy tắc xác định rõ |

Đây là **khung kiểm tra chức năng**, không phải biểu thức thuật toán mà mọi phiên bản SAP đều chạy y hệt. Một số trường hợp trạng thái hoặc chi tiết BOM được kiểm tra ở bước **lưu order**, **bung BOM**, **lập lịch**, **phát hành** hoặc **costing**, tùy hệ thống.

## 4. Kiểm tra BOM và alternative BOM

### 4.1. BOM usage và alternative

Một thành phẩm có thể có BOM cho sản xuất, kỹ thuật hoặc mục đích khác. Cặp **BOM usage + alternative** có ý nghĩa nghiệp vụ; một mã alternative giống nhau ở hai usage không được tự coi là cùng BOM.

Ví dụ:

| Material / plant | Usage | Alternative | Diễn giải |
|---|---|---|---|
| FG-100 / P100 | 1 (ví dụ usage sản xuất) | 01 | Sản xuất từ các nguyên liệu rời |
| FG-100 / P100 | 1 | 02 | Dùng cụm lắp ráp mua ngoài |
| FG-100 / P100 | 1 | 03 | Phương án mới từ tháng 7 |

Giá trị usage **1** thường được dùng trong ví dụ sản xuất ở nhiều hệ thống SAP, nhưng phải kiểm tra customizing tại hệ thống triển khai. Không chọn BOM chỉ vì alternative “01” trùng tên đang tìm.

### 4.2. Kiểm tra dữ liệu header và item

Khi xem BOM, đi từ vật liệu đầu ra đến từng component:

1. Xác định **plant, material, usage, alternative** và **base quantity**. Ví dụ BOM cho 100 sản phẩm, lượng 250 kg ở một component sẽ cho định mức **2,5 kg/sản phẩm** trước khi xét hao hụt, làm tròn và các quy tắc liên quan.
2. Đọc **valid-from**, trạng thái, ngày thay đổi và tham chiếu ECM/change number nếu có. Hiệu lực ở header không thay thế việc kiểm tra hiệu lực **từng BOM item**.
3. Đối chiếu **component material**, số lượng, đơn vị, item category, fixed quantity, component scrap, phantom assembly, alternative item group hoặc thông tin phụ thuộc khác nếu doanh nghiệp sử dụng.
4. Kiểm tra **quy tắc chọn BOM alternative** theo PV, lot size, application hoặc thiết lập lựa chọn khác; đừng mặc định hệ thống luôn lấy alternative có số nhỏ nhất.
5. Nếu có **multi-level BOM**, bung tới cấp bán thành phẩm phù hợp và xem kỳ hiệu lực tại từng cấp; một top-level BOM hợp lệ không bảo đảm mọi linh kiện con đều giải quyết được.

**Ví dụ quy đổi:** BOM cho 10 sản phẩm FG-100 cần 20 chiếc RM-A và 10 chiếc RM-B. Với planned order 400 chiếc, lượng lý thuyết trước hao hụt là:

~~~text
RM-A = 20 / 10 × 400 = 800 chiếc
RM-B = 10 / 10 × 400 = 400 chiếc
~~~

Nếu hệ thống tính khác, cần kiểm tra base quantity, conversion UoM, scrap, fixed quantity, rounding, alternative item và ngày hiệu lực trước khi kết luận BOM sai.

### 4.3. Những ngày thường bị nhầm

- **Ngày tạo BOM:** cho biết dữ liệu được nhập khi nào; không đại diện cho ngày có hiệu lực nghiệp vụ.
- **Valid-from của BOM hoặc BOM item:** ngày bắt đầu dùng dữ liệu tương ứng; change number có thể điều khiển lịch sử hiệu lực.
- **Ngày cần sản xuất:** có thể khác ngày được cấu hình làm BOM explosion date.
- **Valid-from của PV:** điều kiện của phiên bản sản xuất; chưa bảo đảm BOM item bên trong PV cũng phù hợp tại cùng ngày.

## 5. Kiểm tra routing và group counter

Routing mô tả **thực hiện bằng cách nào**. Một thành phẩm có thể có nhiều routing hoặc nhiều counter cho những biến thể sản xuất.

| Trường kiểm tra | Ý nghĩa khi lựa chọn |
|---|---|
| Material assignment + plant | Routing có thực sự gắn với vật liệu và nhà máy cần sản xuất không? |
| Task list type, group, group counter | Xác định biến thể routing cụ thể được PV tham chiếu |
| Usage, status, valid-from | Routing có được phép dùng và đang hiệu lực cho nghiệp vụ không? |
| Lot-size interval | Số lượng sản xuất có thuộc khoảng của routing/counter không? |
| Operations và sequences | Công đoạn có đầy đủ, đúng thứ tự, work center, control key và dữ liệu lịch trình không? |
| Standard values và formulas | Thời gian chuẩn, đơn vị, công thức tính công suất/chi phí có phù hợp không? |
| Component allocation | Vật tư sẽ cấp cho operation nào nếu thiết kế sử dụng phân bổ component theo công đoạn? |

Ví dụ hai routing cho FG-100:

| Routing | Số lượng thích hợp | Công nghệ giả định |
|---|---|---|
| Group RG-100 / counter 01 | 1–499 chiếc | Cắt, lắp ráp thủ công, kiểm tra |
| Group RG-100 / counter 02 | 500–9.999 chiếc | Chuẩn bị cụm, lắp ráp theo chuyền, kiểm tra |
| Group RG-200 / counter 01 | 1–9.999 chiếc từ tháng 7 | Quy trình mới trên dây chuyền thay thế |

Thay đổi routing có thể tác động **thời gian lead time, capacity requirement, kế hoạch công đoạn và chi phí hoạt động**. Nếu BOM đúng nhưng lệnh vẫn có công đoạn sai, cần kiểm tra cả PV, group counter, ngày tham chiếu, trạng thái routing và **thời điểm order đã đọc master data**, không chỉ kiểm tra BOM.

## 6. Production version: liên kết BOM với routing theo ngày và cỡ lô

### 6.1. Các thành phần chính

Production version thường được duy trì theo **material + plant + version ID**. Các thông tin quan trọng bao gồm:

- **Khoảng hiệu lực:** valid-from/valid-to.
- **Khoảng cỡ lô:** lot-size from/to.
- **BOM lựa chọn:** BOM usage và alternative BOM tương ứng.
- **Routing/task list hoặc master recipe:** group/counter và loại task list nếu giải pháp yêu cầu.
- **Tính sẵn sàng:** trạng thái khóa/kiểm tra nhất quán của PV, BOM và routing/recipe.
- **Các thuộc tính khác:** tùy phương thức sản xuất, cấu hình và phần mềm đang dùng.

Trong nhiều luồng của **SAP S/4HANA**, production version có vai trò chủ đạo hoặc bắt buộc khi lựa chọn nguồn sản xuất; trong hệ thống SAP ERP cũ và các nghiệp vụ khác, có thể có những quy tắc chọn BOM/routing không hoàn toàn dựa trên PV. Vì vậy phải kiểm tra **hành vi thực tế** của MRP, planned order và loại production order trong phạm vi dự án.

### 6.2. Quy tắc lựa chọn minh họa

~~~text
Input:
  material, plant, order quantity, reference selection date,
  order/planning scenario, required BOM application.

Candidate PV:
  đúng material + plant
  AND selection date thuộc khoảng hiệu lực PV
  AND quantity (quy đổi đúng UoM) thuộc khoảng lot size PV
  AND PV được phép sử dụng
  AND liên kết BOM và routing/recipe có hiệu lực, phù hợp

Nếu không có ứng viên:
  phân tích lý do thiếu/sai hoặc quy tắc fallback được cấu hình;
  không tự gán một alternative bất kỳ.

Nếu nhiều ứng viên:
  kiểm tra logic ưu tiên/xác định của hệ thống và chính sách doanh nghiệp;
  giải quyết khoảng trùng nếu gây mơ hồ.

Nếu đã chọn ứng viên:
  xác nhận BOM explosion và routing thực sự nhận trên chứng từ.
~~~

Đoạn trên là **logic nghiệp vụ để kiểm thử**, không phải mã SAP hay cam kết rằng hệ thống tự động chọn PV duy nhất trong mọi trường hợp. Một PV hợp lệ theo ngày và lot size nhưng trỏ vào BOM/routing bị khóa hoặc lỗi dữ liệu vẫn **chưa đủ** để kết luận lệnh sẽ chạy được.

### 6.3. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[MRP / yêu cầu tạo lệnh] --> B[Material + plant + số lượng + ngày lựa chọn]
    B --> C[Tìm các production version phù hợp]
    C --> D{Có ứng viên?}
    D -->|Không| X[Kiểm tra master data và quy tắc lựa chọn]
    D -->|Có một hoặc nhiều| E[Kiểm tra trạng thái và quy tắc ưu tiên]
    E --> F[Đối chiếu BOM usage/alternative]
    F --> G[Đối chiếu routing group/counter hoặc recipe]
    G --> H{Đúng hiệu lực và nhất quán?}
    H -->|Không| X
    H -->|Có| I[Bung BOM / lấy operations trên order]
    I --> J[Kiểm tra nhu cầu nguyên liệu, công suất và giá thành]
    X --> K[Sửa dữ liệu hoặc xử lý ngoại lệ theo quy trình]
~~~

## 7. Bộ dữ liệu xuyên suốt: chọn theo ngày và lot size

Giả sử nhà máy **P100** sản xuất **FG-100** với đơn vị cơ sở **chiếc (EA)**. Doanh nghiệp thiết kế ba production version trong năm 2026.

### 7.1. Production version đã phê duyệt

| PV | Ngày bắt đầu | Ngày kết thúc | Lot size (EA) | BOM usage / alternative | Routing group / counter |
|---|---|---|---|---|---|
| **PV-01** | 01/01/2026 | 30/06/2026 | 1–499 | 1 / 01 | RG-100 / 01 |
| **PV-02** | 01/01/2026 | 30/06/2026 | 500–9.999 | 1 / 02 | RG-100 / 02 |
| **PV-03** | 01/07/2026 | 31/12/2026 | 1–9.999 | 1 / 03 | RG-200 / 01 |

Giả định mọi BOM/routing được tham chiếu đều **hiệu lực, đúng trạng thái và đúng plant** trong các khoảng nêu trên; không có quy tắc ưu tiên đặc biệt khác. Các khoảng lot size bao gồm hai đầu mút trong **bộ dữ liệu đào tạo**.

Chú ý: PV-01 và PV-02 có **ngày hiệu lực trùng nhau** nhưng **cỡ lô không trùng**; đây là thiết kế có chủ đích. PV-03 thay thế từ 01/07/2026. Không được xem PV-01 là hợp lệ sau 30/06 chỉ vì BOM alternative 01 vẫn có thể còn tồn tại.

### 7.2. BOM và routing ví dụ

| Alternative BOM | Định mức cho 1 FG-100, trước hao hụt | Routing tương ứng |
|---|---|---|
| **01** | 2 RM-A + 1 RM-B | RG-100 / 01: lắp ráp thủ công |
| **02** | 1 RM-C | RG-100 / 02: lắp ráp theo chuyền |
| **03** | 1 RM-D + 1 RM-E | RG-200 / 01: công nghệ mới |

Các mã RM-A đến RM-E chỉ là nguyên liệu ví dụ. BOM alternative 03 và routing RG-200/01 bắt đầu có hiệu lực từ 01/07/2026; các component cần thiết đều được khai báo hợp lệ từ ngày đó. Trường hợp kỹ thuật thay đổi ngày hiệu lực của một component riêng lẻ phải được kiểm thử bổ sung.

### 7.3. Quyết định trên các yêu cầu sản xuất độc lập

| Yêu cầu | Ngày chọn | Số lượng | PV hợp lệ theo thiết kế | Kết quả mong đợi |
|---|---|---:|---|---|
| PO-A | 20/06/2026 | 400 EA | **PV-01** | BOM 01, routing RG-100/01; cần 800 RM-A + 400 RM-B trước hao hụt |
| PO-B | 20/06/2026 | 500 EA | **PV-02** | BOM 02, routing RG-100/02; cần 500 RM-C |
| PO-C | 30/06/2026 | 499 EA | **PV-01** | Vẫn trong giới hạn lot size và ngày cuối kỳ |
| PO-D | 01/07/2026 | 499 EA | **PV-03** | BOM 03, routing RG-200/01; cần 499 RM-D + 499 RM-E |
| PO-E | 01/07/2026 | 500 EA | **PV-03** | Không được lấy PV-02 vì đã hết hiệu lực |
| PO-F | 01/07/2026 | 10.000 EA | **Không có PV phù hợp** | Kiểm tra lot size/thiết kế hoặc tách nhu cầu theo quy trình; không tự gán PV-03 |
| PO-G | 31/12/2026 | 9.999 EA | **PV-03** | Đúng ngày cuối và cỡ lô tối đa |
| PO-H | 01/01/2027 | 400 EA | **Không có PV theo bộ dữ liệu** | Cần version kỳ mới hoặc xử lý nghiệp vụ khác đã được quy định |

Đây là **tám ca độc lập**. Không cộng dồn PO-A đến PO-H để xét lot size. Nếu trong dự án lot size được kiểm tra theo lượng khác với order quantity hiện tại (chẳng hạn theo quy tắc MRP/chuyển đổi đơn vị cụ thể), phải ghi rõ lượng được hệ thống dùng trong trace và test case.

### 7.4. Chênh lệch dữ liệu có thể dẫn đến chênh lệch giá thành

Giả sử để **so sánh phương án** cho FG-100 (giá hoàn toàn giả định, không bao gồm thuế, hao hụt, overhead và chênh giá thực tế):

| Thành phần chi phí | BOM 01 + routing RG-100/01, cho 1 EA | BOM 02 + routing RG-100/02, cho 1 EA |
|---|---:|---:|
| Vật tư | 2 RM-A × 15.000 + 1 RM-B × 5.000 = **35.000 VND** | 1 RM-C × 42.000 = **42.000 VND** |
| Hoạt động sản xuất | 0,20 giờ × 120.000 = **24.000 VND** | 0,10 giờ × 120.000 = **12.000 VND** |
| **Tổng chi phí định mức minh họa** | **59.000 VND/EA** | **54.000 VND/EA** |

Nếu chọn nhầm hai tổ hợp trên cho cùng **400 EA** trong một phép so sánh giả định, chênh lệch định mức là:

~~~text
400 × (59.000 - 54.000) = 2.000.000 VND
~~~

**Không** coi phép so sánh này là bút toán thực tế: ở bộ dữ liệu PV nêu trên, routing/BOM của PV-02 **không được phê duyệt cho lot 400 EA**. Mục đích là cho thấy rủi ro tài chính khi cấu hình sai lot size, BOM hoặc routing. Chi phí thực tế còn phụ thuộc giá vật tư, suất phí công đoạn, sản lượng thực hiện, phế phẩm, phân bổ và trạng thái chứng từ FI/CO.

## 8. Trình tự thiết lập và xác minh trên hệ thống

Các mã giao dịch sau là **ví dụ quen thuộc trong SAP GUI on-premise**; hệ thống SAP S/4HANA Cloud hoặc giao diện Fiori có thể dùng ứng dụng khác. Chỉ dùng các ứng dụng được cấp quyền và kiểm tra phạm vi tính năng của phiên bản triển khai.

| Bước | Chức năng / ví dụ công cụ | Việc cần thực hiện |
|---|---|---|
| 1. Chốt thiết kế | Tài liệu nghiệp vụ, material master | Xác định thành phẩm, plant, đơn vị tính, phương pháp sản xuất, lot size và mốc chuyển đổi công nghệ |
| 2. Duy trì BOM | CS01/CS02/CS03 (nếu có) | Khai báo/kiểm tra BOM usage, alternative, base quantity, item, ngày hiệu lực và ECM |
| 3. Duy trì routing | CA01/CA02/CA03 (nếu có) | Kiểm tra group/counter, material assignment, lot size, status, operation, work center, standard values |
| 4. Duy trì production version | C223 hoặc chức năng production version trong material master / Fiori phù hợp | Liên kết đúng BOM–routing/master recipe, đặt ngày và lot size, thực hiện consistency check nếu có |
| 5. Kiểm tra tham số lựa chọn | Material master (ví dụ nhóm trường MRP), customizing của loại lệnh và BOM application | Xác nhận cơ chế hệ thống chọn PV/BOM/routing trong nghiệp vụ cần thử |
| 6. Tạo nhu cầu mẫu | MRP, planned order (ví dụ MD04, MD11/MD12/MD13) | Xác minh PV/nguồn sản xuất và nhu cầu component trong từng ca |
| 7. Tạo hoặc chuyển đổi lệnh | Production order (ví dụ CO01/CO02/CO03) | Đọc PV được chốt trên order, BOM explosion date, component list và operation list |
| 8. Kiểm tra chi phí/tích hợp | Cost estimate, production order cost và chứng từ MM/FI/CO tương ứng | So sánh định mức, cấp phát, xác nhận, thành phẩm nhập kho và chênh lệch |

### 8.1. Quy trình kiểm tra chi tiết cho một lệnh

1. **Ghi snapshot đầu vào:** material, plant, order type, quantity + UoM, ngày cần sản xuất, ngày được hệ thống dùng để chọn dữ liệu, trạng thái material.
2. **Liệt kê PV ứng viên:** tại đúng plant/material, lọc ngày và lot size; đối chiếu tình trạng khóa và tính nhất quán.
3. **Mở từng liên kết:** kiểm tra **BOM usage + alternative** và **routing group + counter**/recipe; không dựa vào mô tả tên PV.
4. **Kiểm tra BOM explosion:** theo cùng key date/quantity, xác minh từng item, component validity, lượng cần dùng, thay thế và hao hụt nếu có.
5. **Kiểm tra routing:** đúng routing/counter và operation, work center, control key, thời gian chuẩn, trạng thái và phạm vi lot size.
6. **Tạo planned order hoặc production order thử nghiệm:** so sánh PV thực tế được chọn với dự kiến; nếu có thể chỉ định thủ công, ghi rõ lựa chọn thủ công.
7. **Đối chiếu nhu cầu và công đoạn:** kiểm tra dependent requirements/reservations, operation scheduling, capacity và số lượng component trên order.
8. **Kiểm chứng hệ quả giá thành:** nếu nghiệp vụ hỗ trợ, so sánh cost estimate hoặc planned costs của order; sau khi thực hiện mới đối chiếu chứng từ vật tư và bút toán.

**Lưu ý:** MRP có thể lập planned order trước khi các thao tác xác nhận/costing diễn ra. Việc PV hợp lệ lúc chạy MRP **không có nghĩa** lệnh đã chuyển đổi hôm sau chắc chắn cập nhật sang phiên bản mới. Muốn thay đổi BOM/routing của order hiện hữu, phải phân tích trạng thái order, dữ liệu đã phát sinh và chức năng đọc lại master data theo quy trình.

## 9. Kiểm thử chức năng: dương tính, âm tính và biên

| Test ID | Kích hoạt | Kỳ vọng chức năng |
|---|---|---|
| **TC01** | FG-100/P100, 400 EA, 20/06/2026 | PV-01, BOM 01, RG-100/01; RM-A = 800 và RM-B = 400 trước hao hụt |
| **TC02** | FG-100/P100, 500 EA, 20/06/2026 | PV-02 tại biên thấp; RM-C = 500 |
| **TC03** | FG-100/P100, 499 EA, 30/06/2026 | PV-01 trong ngày hiệu lực cuối |
| **TC04** | FG-100/P100, 499 EA, 01/07/2026 | PV-03 ngay ngày đầu, BOM 03/routing mới |
| **TC05** | FG-100/P100, 10.000 EA, 01/07/2026 | Không có PV theo bộ dữ liệu; xác minh thông báo/hành vi hệ thống, không im lặng dùng version sai |
| **TC06** | Đổi plant sang P200, không có PV tương ứng | Không sử dụng nhầm PV của P100; kiểm tra hành vi thiếu nguồn sản xuất |
| **TC07** | Giữ PV-03 nhưng thay BOM alternative 03 thành chưa hiệu lực trước 10/07 (trong bản sao kiểm thử) | Xác định lỗi liên kết hoặc explosion theo bước thực tế; không kết luận chỉ dựa vào ngày PV |
| **TC08** | Routing RG-200/01 hết hiệu lực hoặc trạng thái không cho dùng (trong bản sao kiểm thử) | Phát hiện routing không hợp lệ dù PV còn ngày/lot size phù hợp |
| **TC09** | Thêm PV khác trùng cả ngày lẫn lot size với PV-03 (trong bản sao kiểm thử) | Ghi nhận lựa chọn thực tế/ưu tiên và xử lý vùng trùng; không giả định thứ tự mã quyết định |
| **TC10** | Đặt ngày tạo order 28/06 nhưng ngày tham chiếu explosion/selection 03/07 | Xác định **ngày hệ thống thực dùng** và PV/BOM/routing kết quả; không suy từ ngày tạo |
| **TC11** | Tăng quantity order từ 499 lên 500 sau khi đã đọc BOM/routing | Kiểm tra PV/lot size và khả năng phải đọc lại master data; không mặc định component/operation sẽ tự đổi |
| **TC12** | Giữ PV đúng nhưng đổi UoM hoặc giá trị quy đổi (bản sao kiểm thử) | Xác minh lot size, base quantity và component quantity sau conversion |

Với các ca âm tính, môi trường thử nghiệm phải được phép thay đổi dữ liệu chủ **mà không làm ảnh hưởng dữ liệu sản xuất đang vận hành**. Ghi nhận kết quả thực tế ở đúng giai đoạn lỗi: **MRP, tạo planned order, chuyển đổi production order, bung BOM, lập lịch, phát hành hoặc costing**. Không gộp mọi lỗi vào nhãn “không tạo được order”.

### 9.1. Biểu mẫu ghi kết quả

| Trường chứng cứ | Ví dụ cách ghi |
|---|---|
| Test ID, material, plant | TC04, FG-100, P100 |
| Ngày được hệ thống sử dụng | 01/07/2026, chỉ rõ trường ngày/logic áp dụng |
| Quantity và UoM | 499 EA |
| PV dự kiến / thực tế | PV-03 / PV-03 |
| BOM dự kiến / thực tế | Usage 1, alternative 03 / usage 1, alternative 03 |
| Routing dự kiến / thực tế | RG-200 / 01 ở cả hai |
| Component và operations | 499 RM-D, 499 RM-E; các operation theo RG-200/01 |
| Chứng từ và trạng thái | Số planned/production order, thời điểm xác nhận, tình trạng lỗi nếu có |
| Kết quả | PASS/FAIL và bằng chứng đủ truy vết |

## 10. Chẩn đoán sai lệch thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Cách phân biệt |
|---|---|---|
| Không có production version phù hợp | Sai plant/material, ngoài hạn, ngoài lot size, thiếu PV hoặc PV bị khóa | So sánh ngày và quantity thực sự dùng với từng khoảng PV |
| PV được chọn nhưng không bung được BOM | Sai usage/alternative, BOM/item chưa hiệu lực, status, ECM, application hoặc dữ liệu component | Mở BOM đúng key date và kiểm tra từng level/item |
| PV đúng nhưng routing sai | Sai group/counter, material assignment, status, lot size, ngày hiệu lực hoặc order chưa đọc lại master data | So sánh routing gắn trong PV với task list thực tế trên order |
| Cùng vật liệu/ngày nhưng chọn hai PV khác nhau | Khác quantity/lot-size, plant, thủ công chỉ định PV, hoặc cấu hình nghiệp vụ khác | Ghi lại toàn bộ điều kiện lựa chọn và log quyết định |
| Đổi date nhưng component vẫn cũ | Ngày dùng để explosion khác ngày sửa, order đã chứa snapshot master data hoặc chưa re-explode | Kiểm tra explosion date, phiên bản order và chức năng đọc lại |
| Lượng RM-A khác phép tính | Base quantity, UoM, scrap, fixed quantity, rounding, alternative items hoặc phân bổ component | Tính lại từ item và so kết quả explosion trên order |
| Planned costs cao hơn định mức dự kiến | Chọn routing/operation/cost rate/BOM sai hoặc tiêu hao dự kiến khác | So BOM + routing + standard values và dữ liệu costing |
| Chi phí thực tế không khớp planned costs | Sai lệch xuất kho, thời gian xác nhận, sản lượng, phế phẩm, giá thực tế hoặc chưa ghi sổ | Đối chiếu từng chứng từ movement/confirmation/FI/CO |

**Thứ tự khoanh vùng nên dùng:** **plant/material → ngày/lot size → PV → BOM usage/alternative → routing group/counter → component/operation → planned order/production order → material movement/confirmation → FI/CO**. Làm theo thứ tự này giúp tách lỗi **dữ liệu chủ** khỏi lỗi **đồng bộ order đã tạo** và lỗi **ghi nhận thực tế**.

## 11. Đối chiếu ảnh hưởng đến MM, FI và CO

Việc chọn sai BOM hoặc routing có thể tạo sai lệch tài chính dù production order vẫn được phát hành và sản phẩm vẫn hoàn thành.

### 11.1. Chuỗi kiểm tra

~~~mermaid
flowchart LR
    A[PV + BOM + Routing] --> B[MRP / Planned Order]
    B --> C[Production Order]
    C --> D[Reservations / Requirements]
    C --> E[Operations / Planned Costs]
    D --> F[Goods Issue linh kiện]
    E --> G[Confirmation công đoạn]
    F --> H[Actual Costs trên lệnh]
    G --> H
    H --> I[Goods Receipt thành phẩm]
    I --> J[Đối chiếu / Settlement FI-CO theo cấu hình]
~~~

Ở một luồng sản xuất rời rạc có tích hợp MM/FI/CO:

1. **MRP** dự kiến lượng nguyên liệu từ BOM. Nếu sai alternative, nhu cầu mua/di chuyển nguyên liệu cũng có thể sai.
2. **Production order** mang component list và operations. Planned costs phụ thuộc master data được chọn cùng các quy tắc tính giá của hệ thống.
3. **Goods issue** cho lệnh (ví dụ movement type **261** trong nhiều quy trình chuẩn) giảm tồn kho và ghi chi phí lên đối tượng liên quan theo phương pháp định giá/cấu hình.
4. **Confirmation** ghi nhận sản lượng, thời gian công đoạn và dữ liệu hoạt động; actual activity cost phụ thuộc cách ghi nhận và định giá hoạt động CO.
5. **Goods receipt** thành phẩm (ví dụ movement type **101** trong nhiều quy trình chuẩn) cập nhật tồn kho thành phẩm và các bút toán liên quan theo cấu hình.
6. Khi xử lý **variance/WIP/settlement**, cần so planned/target/actual costs và chứng từ FI/CO đúng đối tượng lệnh/kỳ kế toán.

Movement type, đối tượng chi phí, cách tính WIP, định giá, sản xuất make-to-stock hay make-to-order và khả năng ghi sổ cụ thể đều phụ thuộc thiết kế thực tế; không suy ra một bút toán Nợ/Có duy nhất từ tên giao dịch.

### 11.2. Bảng đối chiếu chứng từ

| Nguồn | Cần đối chiếu | Gợi ý khi phát hiện sai |
|---|---|---|
| Material/BOM/routing/PV | Phiên bản, ngày hiệu lực, alternative/counter, lượng định mức | Chứng minh master data tại **ngày order đọc** |
| Planned order / MRP | PV/nguồn sản xuất, dependent requirements, ngày và lot size | Xem MRP sử dụng phương án nào |
| Production order | PV chốt trên lệnh, BOM explosion date, reservations, operations, planned costs | Phân biệt snapshot trên order và master data hiện tại |
| MM material documents | Component, số lượng issue/return, giá trị vật tư, ngày hạch toán | Tìm tiêu hao vượt/thiếu so với BOM |
| Production confirmation | Công đoạn, giờ, yield/scrap, ngày xác nhận | Tìm hoạt động sai routing hoặc vượt thời gian chuẩn |
| FI/CO postings | Tài khoản, cost element, đối tượng tập hợp chi phí, kỳ, actual cost, variance | Phân biệt **sai lựa chọn PV** với **sai giá/ghi nhận thực tế** |

Nếu routing đúng nhưng actual labor cost cao, nguyên nhân có thể là giờ thực hiện, giá hoạt động hoặc posting, không nhất thiết là routing. Ngược lại, nếu sản lượng và tiêu hao thực tế gần định mức mà planned costs đã sai ngay từ đầu, nên ưu tiên kiểm tra BOM/routing/PV và costing master data.

## 12. Bài thực hành tự kiểm tra

Sử dụng **toàn bộ dữ liệu giả lập ở mục 7**, giả định tất cả PV/BOM/routing trong bảng đã ở trạng thái cho phép, đơn vị lượng là EA, ngày trong khoảng bao gồm ngày bắt đầu và ngày kết thúc.

**Đề bài A – Xác định nguồn sản xuất**

1. Yêu cầu sản xuất FG-100 tại P100 vào **29/06/2026**, lượng **480 EA**. Hãy chọn PV, BOM, routing và tính lượng linh kiện lý thuyết.
2. Yêu cầu cùng vật liệu/plant vào **29/06/2026**, lượng **800 EA**. Hãy chọn PV, BOM, routing và lượng linh kiện.
3. Yêu cầu ngày **02/07/2026**, lượng **800 EA**. Có còn dùng PV ở câu 2 được không? Giải thích điều kiện ngày.
4. Yêu cầu ngày **02/07/2026**, lượng **10.000 EA**. Trước khi điều chỉnh lot size hoặc chia lệnh, phải kiểm tra những gì?

**Đề bài B – Truy vết nguyên nhân**

Giả sử planned order 480 EA ngày 29/06 được ghi PV-01 nhưng production order sau khi chuyển đổi lại hiển thị BOM alternative 02. Hãy xác định **ít nhất bốn dữ liệu/chứng cứ** cần thu thập để phân biệt: (i) ngày lựa chọn khác nhau, (ii) thay đổi production version, (iii) người dùng chọn/đọc lại thủ công, (iv) cấu hình lựa chọn BOM hoặc lịch sử ECM.

### Gợi ý đáp án để tự đối chiếu

| Câu | Đáp án theo bộ dữ liệu | Lý do |
|---|---|---|
| A1 | **PV-01**, BOM 01, RG-100/01; 960 RM-A + 480 RM-B | 480 thuộc 1–499 và ngày còn trước 30/06 |
| A2 | **PV-02**, BOM 02, RG-100/02; 800 RM-C | 800 thuộc 500–9.999 trước 30/06 |
| A3 | **PV-03**, BOM 03, RG-200/01; 800 RM-D + 800 RM-E | PV-02 hết hiệu lực từ sau 30/06 |
| A4 | **Không có PV hợp lệ** trong dữ liệu; xem lại giới hạn lot size và yêu cầu nghiệp vụ | 10.000 vượt mức cao nhất 9.999 của PV-03 |

Với **B**, cần tối thiểu: (1) material/plant và quantity của cả hai chứng từ; (2) ngày hệ thống dùng để chọn PV và BOM explosion date; (3) PV và BOM usage/alternative ghi trong planned order/production order; (4) lịch sử thay đổi order, thao tác chọn thủ công/re-read master data nếu có; (5) hiệu lực dữ liệu BOM/ECM và cấu hình BOM application, order type, selection method. Chỉ khi có bằng chứng về bước đổi từ 01 sang 02 mới xác định nguyên nhân và biện pháp khắc phục.

## 13. Ghi nhớ để áp dụng trong dự án SAP Functional

- Một lựa chọn **đúng ngày** vẫn có thể **sai lot size, plant, trạng thái hoặc tham chiếu BOM/routing**.
- Production version gắn với phương án sản xuất, nhưng phải kiểm tra **BOM item và routing operation thực sự** ở ngày/cỡ lô mà chứng từ sử dụng.
- Khi dữ liệu chủ đổi sau khi tạo order, **master data hiện tại không tự mô tả lại lịch sử của lệnh**; hãy đọc chính component/operation trên order.
- Cần kiểm thử **biên đầu/cuối ngày**, **biên nhỏ/lớn của lot size**, **thiếu PV**, **PV chồng lấn** và **liên kết tới BOM/routing không hợp lệ**.
- Truy vết xuyên PP → MM → FI/CO cho phép xác định chi phí sai xuất phát từ **dự kiến/BOM/routing** hay từ **xuất vật tư, xác nhận, định giá hoặc ghi sổ thực tế**.
