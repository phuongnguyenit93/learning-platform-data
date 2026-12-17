# Xác định điểm bàn giao giữa phòng ban và nguyên nhân chờ đợi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **điểm bàn giao** (*handoff*) trong quy trình liên phòng ban và phân biệt thời gian thực hiện với thời gian nằm chờ.
2. Khảo sát luồng công việc **AS-IS (hiện trạng)** bằng phỏng vấn, quan sát, chứng từ và nhật ký hệ thống mà không chỉ dựa vào quy trình trên giấy.
3. Lập bản đồ giao tiếp và bàn giao giữa các vai trò, xác định đầu vào/đầu ra, điều kiện nhận, người chịu trách nhiệm và các vòng trả lại.
4. Đo thời gian chờ bằng dữ liệu theo từng giao dịch, phân tách hàng đợi, thiếu thông tin, phê duyệt, đồng bộ hệ thống và những khoảng chờ bắt buộc.
5. Tìm nguyên nhân gốc có bằng chứng, ưu tiên vấn đề và biến kết quả khảo sát thành yêu cầu **TO-BE**, fit-gap, tích hợp, phân quyền và tiêu chí kiểm thử ERP.
6. Tránh “tự động hóa nguyên trạng” khi quy trình đã có điểm nghẽn, giao trách nhiệm không rõ hoặc kiểm soát nghiệp vụ chưa đầy đủ.

Bài học thuộc chương **Khảo sát hiện trạng** của **ERP_IMPLEMENTATION**. Khi lập kế hoạch và triển khai ERP, từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành, việc hiểu đúng cách các bộ phận chuyển giao công việc giúp thiết kế quy trình, dữ liệu, quyền, tích hợp và kế hoạch chuyển đổi hệ thống thực tế hơn.

## 1. Điểm bàn giao là gì và tại sao phải khảo sát?

**Điểm bàn giao** là ranh giới trong luồng nghiệp vụ tại đó một người, nhóm, phòng ban hoặc hệ thống chuyển trách nhiệm xử lý một **đối tượng công việc cụ thể** cho bên tiếp theo. Đối tượng có thể là đơn hàng, yêu cầu mua, phiếu nhập kho, hóa đơn, lệnh sản xuất, đề nghị thanh toán hoặc hồ sơ nhân sự.

Một điểm bàn giao đủ rõ thường có:

- **Tín hiệu kích hoạt:** điều kiện hoặc sự kiện làm phát sinh việc chuyển tiếp.
- **Đối tượng và dữ liệu:** chứng từ, số tham chiếu, phiên bản và thông tin bên nhận cần.
- **Bên giao và bên nhận:** ai gửi, ai nhận và ai chịu trách nhiệm khi hồ sơ chưa đủ.
- **Điều kiện sẵn sàng:** tiêu chí để công việc có thể được tiếp nhận hợp lệ.
- **Kết quả mong đợi:** bên nhận phải ra quyết định hoặc hoàn tất thao tác nào.
- **Mốc thời gian:** lúc gửi, lúc nhận/được ghi vào hàng đợi, lúc bắt đầu và lúc kết thúc xử lý.
- **Đường đi ngoại lệ:** điều kiện trả lại, sửa thông tin, leo thang hoặc hủy yêu cầu.

Ví dụ: nhân viên bán hàng hoàn tất đơn, chuyển bộ phận tài chính kiểm tra hạn mức tín dụng. Bàn giao này có thể đi qua email, bảng tính, phần mềm bán hàng hoặc một tác vụ ERP. Nếu hồ sơ không có mã khách hàng, trạng thái công nợ hoặc điều khoản thanh toán, bộ phận tài chính có thể không thể xử lý dù đã “nhận email”.

**Có hoạt động gửi đi chưa có nghĩa việc bàn giao đã có thể xử lý.** Khi khảo sát, phải phân biệt:

1. Bên giao **đã gửi** hay chưa.
2. Đối tượng công việc đã **đủ điều kiện nhận** hay chưa.
3. Bên nhận đã **biết có việc** và nhận trách nhiệm hay chưa.
4. Bên nhận đã **bắt đầu xử lý** hay chưa.
5. Bên nhận đã **hoàn thành và chuyển tiếp** hay chưa.

Nếu chỉ đo thời điểm gửi và hoàn thành cuối cùng, doanh nghiệp sẽ khó biết chậm trễ nằm ở hàng đợi, thiếu dữ liệu, chờ người duyệt hay do thao tác thực tế mất thời gian.

## 2. Phân biệt luồng nghiệp vụ, luồng thông tin và luồng trách nhiệm

Một giao dịch ERP thường đi qua ba luồng có liên quan nhưng không trùng nhau.

| Luồng cần quan sát | Câu hỏi khi khảo sát | Ví dụ |
|---|---|---|
| **Luồng nghiệp vụ** | Công việc được thực hiện theo thứ tự nào; khi nào đủ điều kiện đi tiếp? | Tạo đơn → kiểm tra công nợ → xác nhận tồn → giao hàng. |
| **Luồng thông tin/dữ liệu** | Thông tin nằm ở đâu, được chuyển dưới dạng nào, ai nhập lại hoặc đối soát? | Mã khách hàng được chép từ CRM vào Excel rồi nhập lại ở phần mềm kế toán. |
| **Luồng trách nhiệm và phê duyệt** | Ai có quyền thực hiện, quyết định, xác nhận và xử lý ngoại lệ? | Kế toán công nợ kiểm tra hạn mức; trưởng phòng tài chính phê duyệt vượt hạn mức. |

Một vấn đề có thể tồn tại dù **luồng nghiệp vụ trên sơ đồ có vẻ hợp lý**. Ví dụ, đơn bán đã chuyển sang kho nhưng dữ liệu giữ hàng không được đồng bộ; kho phải gọi điện cho bán hàng. Ngược lại, dữ liệu có thể đã đồng bộ nhưng không có ai chịu trách nhiệm nhận các đơn bị treo.

Để thiết kế ERP, cần khảo sát cả giao dịch **chạy thuận lợi**, giao dịch **thiếu thông tin**, giao dịch **vượt giới hạn kiểm soát** và giao dịch **bị hệ thống từ chối**. Nếu chỉ phỏng vấn cách xử lý trường hợp lý tưởng, những điểm bàn giao gây chậm thường không xuất hiện.

### 2.1. Những loại điểm bàn giao thường gặp

| Loại bàn giao | Ví dụ | Rủi ro |
|---|---|---|
| **Nối tiếp giữa bộ phận** | Bán hàng chuyển tài chính; tài chính chuyển kho | Chờ nhận việc, chờ xác minh, không rõ ưu tiên. |
| **Xin quyết định/phê duyệt** | Mua hàng cần cấp có thẩm quyền duyệt vượt ngân sách | Người duyệt vắng, cấp duyệt không rõ, quy định phải làm lại. |
| **Phối hợp song song** | Kho, tài chính và mua hàng cùng kiểm tra một trường hợp lệch nhập hàng | Mỗi bên chờ câu trả lời của bên khác, chưa có người điều phối. |
| **Chuyển người sang hệ thống** | Nhân viên xác nhận đơn, hệ thống gửi sang WMS | Đồng bộ chậm, thông điệp lỗi, giao dịch lặp hoặc thất lạc. |
| **Chuyển hệ thống sang người** | ERP đưa đơn ngoại lệ vào hàng đợi xử lý | Không có chủ hàng đợi, không có cảnh báo hoặc quy tắc xử lý. |
| **Trả lại để sửa** | Kế toán trả hóa đơn cho mua hàng vì thiếu mã nhà cung cấp | Làm lại, nhập liệu nhiều lần, mất ngữ cảnh về lỗi. |

Bản đồ hiện trạng phải chỉ ra **điểm quay vòng** và **điểm không có chủ**, không dừng ở các mũi tên một chiều trên quy trình chuẩn.

## 3. Chọn ranh giới khảo sát theo giao dịch đầu–cuối

Trước khi vẽ sơ đồ, nhóm khảo sát cần thống nhất phạm vi. Có thể chọn các chuỗi phổ biến:

- **Order-to-Cash (O2C):** nhận đơn → kiểm tra điều kiện → xuất/giao → lập hóa đơn → ghi nhận công nợ/thu tiền.
- **Procure-to-Pay (P2P):** đề nghị mua → duyệt → đặt hàng → nhận hàng → đối chiếu hóa đơn → thanh toán.
- **Plan-to-Produce:** dự báo/đơn hàng → kế hoạch → cấp vật tư → sản xuất → nhập thành phẩm.
- **Record-to-Report (R2R):** nhận giao dịch nguồn → đối chiếu → hạch toán → khóa sổ → báo cáo.

Đối với mỗi chuỗi, ghi rõ **sự kiện bắt đầu**, **sự kiện kết thúc**, **đơn vị theo dõi**, **biến thể** và **ngoài phạm vi**. Chẳng hạn, với O2C giai đoạn đầu:

- Bắt đầu: một đơn bán hàng hợp lệ được tạo trên hệ thống nguồn.
- Kết thúc: đơn được giao, lập hóa đơn và tạo công nợ đúng quy định.
- Đối tượng quan sát: **một đơn bán hàng** có mã duy nhất; khi tách giao nhiều lần phải quy định cách theo dõi từng dòng hoặc từng chuyến.
- Biến thể: đủ hàng, thiếu hàng, vượt hạn mức, thay đổi đơn, giao thiếu, trả hàng.
- Ngoài phạm vi của lượt khảo sát này: xử lý thu hồi nợ quá hạn, nếu dự án chưa bao gồm.

Không thể đo thời gian chờ nhất quán nếu một người tính từ lúc **khách hàng gửi yêu cầu**, người khác tính từ lúc **đơn được duyệt**, còn người thứ ba lấy thời điểm **hàng đã xuất kho**.

### 3.1. Xác định “đơn vị một ca” trước khi đo

Một đơn có ba dòng hàng có thể phát sinh ba lần xuất kho. Một hóa đơn có thể đối chiếu với nhiều phiếu nhận. Khi hệ thống dùng nhiều mã tham chiếu, phải có quy tắc ghép và tránh đếm lặp.

| Cần thống nhất | Vì sao quan trọng |
|---|---|
| Mã giao dịch gốc (*case ID*) | Nối sự kiện từ nhiều phòng ban/hệ thống vào đúng một luồng. |
| Mã cha–con | Theo dõi đơn tổng, dòng đơn, lần giao, lần hóa đơn và lần xử lý ngoại lệ. |
| Trạng thái bắt đầu/kết thúc | Xác định đúng thời gian xử lý và số giao dịch còn tồn. |
| Loại giao dịch | Không trộn đơn thường với đơn cần kiểm soát đặc biệt. |
| Kênh, chi nhánh, người phụ trách | Phân tích khác biệt thực tế và phân quyền dữ liệu. |
| Mốc thời gian và múi giờ | Tránh sai lệch khi hệ thống lưu UTC, phòng ban xem giờ địa phương hoặc ghi theo ngày. |

## 4. Thu thập bằng chứng hiện trạng từ nhiều nguồn

Mục tiêu khảo sát là **tái dựng việc thực sự xảy ra**. Sơ đồ quy trình do quản lý cung cấp mô tả quy định; nhật ký và hồ sơ giao dịch cho thấy hành vi thực tế. Hai nguồn có thể khác nhau.

| Nguồn | Lấy được gì | Giới hạn cần kiểm tra |
|---|---|---|
| **Phỏng vấn** nhân sự tuyến đầu và chủ quy trình | Quy tắc ngầm, ngoại lệ, điểm chờ và lý do phải gọi/nhắc người khác | Người được hỏi có thể nhớ tình huống nổi bật hơn giao dịch bình thường. |
| **Quan sát trực tiếp** (*shadowing*) | Thao tác ngoài hệ thống, chuyển file, tìm người ký, nhập lại dữ liệu | Chỉ phản ánh những ca và thời điểm được quan sát. |
| **Chứng từ và mẫu biểu** | Trường bắt buộc, chữ ký, bản đính kèm, điểm phê duyệt | Có thể không thể hiện thời điểm nhận và bắt đầu xử lý. |
| **Nhật ký ứng dụng/workflow** | Tạo, gửi, nhận, phân công, bắt đầu, hoàn tất, trả lại, thay trạng thái | Một log “updated” không nhất thiết có nghĩa người dùng thực sự xử lý. |
| **Email, ticket hoặc hàng đợi tích hợp** | Thời điểm yêu cầu, thông báo, lỗi, retry, phản hồi | Chỉ thu thập những dữ liệu đã được phê duyệt và phù hợp yêu cầu bảo mật. |
| **Báo cáo vận hành và KPI** | Khối lượng giao dịch, tồn đọng, tỷ lệ lỗi và thời gian theo kỳ | Có thể là số tổng hợp, thiếu ID để truy vấn từng ca. |

Cần chọn mẫu gồm **nhiều giao dịch**, bao phủ giai đoạn cao điểm/thấp điểm, phòng ban, chi nhánh và ngoại lệ liên quan. Đừng suy luận rằng vấn đề xảy ra thường xuyên chỉ từ một trường hợp phỏng vấn. Với dữ liệu cá nhân hoặc bí mật kinh doanh, dùng bản ẩn danh/tối thiểu cần thiết và cấp quyền đọc phù hợp.

### 4.1. Bộ câu hỏi phỏng vấn bên giao và bên nhận

**Hỏi bên giao:**

1. Đầu ra nào được coi là hoàn tất trước khi chuyển?
2. Hồ sơ tối thiểu có những trường, tài liệu và phê duyệt nào?
3. Chuyển bằng gì: ERP, email, Excel, chat, giấy hay API?
4. Làm sao biết bên nhận đã chấp nhận?
5. Có phải gọi điện/nhắc hoặc gửi lại không? Lý do và tần suất?
6. Nếu bị trả lại, ai sửa và lưu vết thay đổi ở đâu?

**Hỏi bên nhận:**

1. Nhận việc trong hàng đợi nào; ai có trách nhiệm theo dõi?
2. Khi nào coi hồ sơ là đủ để bắt đầu?
3. Xếp thứ tự ưu tiên theo hạn, giá trị, khách hàng hay người yêu cầu?
4. Thường chờ thông tin, quyền duyệt, người xử lý hay hệ thống ở bước nào?
5. Thời điểm bắt đầu và hoàn tất có được ghi nhận không?
6. Nếu hồ sơ thiếu hoặc sai, chuyển lại cho ai và có mã lý do không?

**Hỏi chủ quy trình:** quy tắc nào bắt buộc vì kiểm soát và quy tắc nào là tập quán; ai được thay đổi chúng; rủi ro gì nếu rút ngắn hoặc bỏ một bước?

Cần so sánh lời kể của **hai đầu bàn giao** và kiểm tra với vài ca cụ thể. Bên giao có thể nói “đã gửi từ sáng”, bên nhận nói “đến chiều mới đủ chứng từ”. Cả hai có thể đúng vì đang dùng **mốc bắt đầu khác nhau**.

## 5. Vẽ bản đồ AS-IS có “làn” phòng ban

Sử dụng sơ đồ dòng quy trình dạng **swimlane**, BPMN hoặc bảng sự kiện; hình thức nào cũng được nếu người đọc nhìn thấy **ai làm gì, điều kiện chuyển tiếp, hàng đợi và đường đi trả lại**.

Sơ đồ dưới đây minh họa một **nhánh đơn bán thiếu tồn kho**, không phải quy trình bắt buộc cho mọi doanh nghiệp:

~~~mermaid
flowchart LR
    A["Bán hàng: Tạo và kiểm tra đơn"] --> B{"Hồ sơ đủ?"}
    B -- "Chưa" --> A
    B -- "Đủ" --> C["Tài chính: Kiểm tra công nợ"]
    C --> D{"Được phép xử lý?"}
    D -- "Cần sửa hoặc duyệt ngoại lệ" --> E["Trả lại / xin phê duyệt"]
    E --> A
    D -- "Đạt" --> F["Kho: Kiểm tra khả dụng"]
    F --> G{"Đủ hàng?"}
    G -- "Đủ" --> H["Kho: Chuẩn bị giao"]
    G -- "Thiếu" --> I["Mua hàng: Đề xuất bổ sung"]
    I --> J["Người có thẩm quyền: Phê duyệt"]
    J --> K["Mua hàng / Kho: Thực hiện và cập nhật tồn"]
    K --> H
    H --> L["Kế toán: Nhận kết quả giao và xử lý hóa đơn"]
~~~

Khi khảo sát thực tế, vẽ mỗi vai trò/hệ thống vào **làn riêng** và bổ sung bước chờ hoặc hoạt động ngoài hệ thống. Trong ví dụ trên, mũi tên C → F không tiết lộ rằng kho có thể phải chờ tài chính gửi mã xác nhận qua email; đây chính là thông tin cần bổ sung vào **bảng bàn giao**.

### 5.1. Bảng bàn giao giữa các phòng ban

| Điểm bàn giao | Bên giao → bên nhận | Đầu vào và điều kiện sẵn sàng | Đầu ra mong đợi | Câu hỏi khảo sát chờ đợi |
|---|---|---|---|---|
| H1 | Bán hàng → tài chính | Đơn, mã khách, điều khoản thanh toán, hạn mức/ngoại lệ | Xác nhận tín dụng hoặc quyết định xử lý | Đợi được phân công, thiếu thông tin hay đợi người duyệt? |
| H2 | Tài chính → kho | Đơn được giải phóng xử lý; thông tin giao hàng đủ | Xác nhận tồn khả dụng và kế hoạch xuất | Kho có biết ngay khi trạng thái thay đổi; có phải kiểm tra thủ công? |
| H3 | Kho → mua hàng | Thiếu hàng đã được xác nhận, mã hàng và số lượng thiếu | Đề nghị mua/điều chuyển theo quy tắc | Chờ xác minh tồn, đơn vị tính hoặc hạn mức mua? |
| H4 | Mua hàng → người phê duyệt | Phương án bổ sung, ngân sách, nhà cung cấp, lý do | Quyết định có lưu vết | Tắc do ngưỡng duyệt, người duyệt vắng hay hồ sơ chưa đủ? |
| H5 | Kho/giao hàng → kế toán | Chứng từ giao/nhận, mã đơn, số lượng, trạng thái | Hóa đơn/công nợ đúng dữ liệu đã giao | Bên kế toán phải nhập lại hoặc đối chiếu thủ công? |

Với mỗi H1–H5, tài liệu khảo sát cần có **chủ của hàng đợi**, **mốc nhận**, **cơ chế phát hiện hồ sơ thiếu**, **điểm leo thang** và **mức thời gian chờ thực tế**. Không nên tự xác định SLA mới khi chưa được người có thẩm quyền phê duyệt.

## 6. Đo thời gian xử lý và thời gian chờ

Trước hết, xác định **đồng hồ đo**: thời gian trôi thực tế từ hai dấu thời gian (*calendar elapsed time*) hay thời gian trong giờ làm việc đã thống nhất (*business time*). Hai loại cho kết quả khác nhau khi đi qua nghỉ trưa, ngày nghỉ và ca trực.

Với một giao dịch đã kết thúc và có đủ dấu thời gian, có thể phân rã:

\[
T_{\text{lead}}=T_{\text{thao tác lần đầu}}+T_{\text{làm lại}}+T_{\text{chờ}}
\]

Trong đó:

- **Lead time:** từ sự kiện bắt đầu đến sự kiện kết thúc đã định nghĩa.
- **Thao tác lần đầu:** thời gian chủ động thực hiện các công việc cần thiết, theo chuẩn đo đã thống nhất.
- **Làm lại (*rework*):** thời gian hoạt động bổ sung do lỗi, thiếu dữ liệu hoặc quyết định phải sửa; tách riêng nếu muốn nhìn chi phí chất lượng.
- **Chờ:** thời gian công việc không được xử lý chủ động, gồm nằm trong hàng đợi, chờ duyệt, chờ bổ sung thông tin, chờ lịch hoặc chờ đồng bộ.

Công thức là mô hình phân loại **không đếm trùng thời gian**. Nếu một số bước xử lý song song, không được cộng tổng giờ công của nhiều người thành lead time của một giao dịch; cần đo theo **đường thời gian thực** và quy tắc phân loại nhất quán.

Để đo thời gian của một điểm bàn giao cụ thể:

\[
T_{\text{chờ bàn giao}}
= t_{\text{bắt đầu xử lý bên nhận}}-t_{\text{sẵn sàng chuyển}}
\]

Công thức chỉ dùng trực tiếp khi hai mốc đại diện cho **cùng một đối tượng công việc**, thời gian có thứ tự hợp lệ, chưa tính trùng và đối tượng thật sự đã sẵn sàng để bên nhận xử lý. Nếu hồ sơ chưa đủ, ghi rõ khoảng **“chờ bổ sung thông tin”**; không quy toàn bộ thời gian ấy thành lỗi chậm của bên nhận.

### 6.1. Ví dụ đo một đơn bán hàng

**Giả định minh họa:** Đơn **DH-017** có 10 sản phẩm, kho còn 7, cần đề xuất bổ sung 3. Tất cả dấu thời gian cùng ngày, cùng múi giờ. Bảng dùng **phút thời gian trôi thực tế**, bao gồm mọi khoảng nghỉ nằm trong khung thời gian; chưa loại trừ giờ nghỉ trưa và không dùng để kết luận vi phạm SLA giờ làm việc.

| Khoảng thời gian | Công việc/trạng thái | Phân loại | Số phút |
|---|---|---|---:|
| 08:00–08:45 | Bán hàng lập và kiểm tra đơn | Thao tác | 45 |
| 08:45–10:15 | Đơn đã đủ hồ sơ, chờ tài chính bắt đầu kiểm tra | Chờ H1 | 90 |
| 10:15–11:00 | Tài chính kiểm tra hạn mức và xác nhận | Thao tác | 45 |
| 11:00–13:00 | Đơn chuyển kho, chờ kho tiếp nhận xử lý | Chờ H2 | 120 |
| 13:00–13:40 | Kho xác nhận số lượng khả dụng | Thao tác | 40 |
| 13:40–14:40 | Yêu cầu thiếu 3 sản phẩm chờ mua hàng | Chờ H3 | 60 |
| 14:40–15:10 | Mua hàng chuẩn bị phương án bổ sung | Thao tác | 30 |
| 15:10–16:10 | Phương án chờ cấp có thẩm quyền duyệt | Chờ H4 | 60 |
| 16:10–16:30 | Người có thẩm quyền rà soát và phê duyệt | Thao tác | 20 |
| **Tổng** | **08:00–16:30** | | **510** |

Trong ca này:

\[
T_{\text{thao tác}}=45+45+40+30+20=180\text{ phút}
\]

\[
T_{\text{chờ}}=90+120+60+60=330\text{ phút}
\]

\[
T_{\text{lead}}=180+330=510\text{ phút}=8\text{ giờ }30\text{ phút}
\]

\[
\text{Tỷ trọng chờ}=\frac{330}{510}\times100\%\approx64{,}7\%
\]

Đơn đang được đo **đến lúc phương án bổ sung được phê duyệt**; chưa bao gồm việc mua về, nhập kho, giao hàng và phát hành hóa đơn. Vì vậy, kết quả **không phải lead time toàn bộ O2C**. Trong mẫu, H2 có khoảng chờ lớn nhất (120 phút), nhưng **chưa đủ căn cứ** kết luận kho là nguyên nhân gốc: khoảng 11:00–13:00 có thể chứa giờ nghỉ, lịch xếp việc, chờ dữ liệu hoặc một kiểm soát bắt buộc chưa được ghi nhận.

Cần bổ sung bằng chứng từ log và phỏng vấn, đo nhiều giao dịch với cùng định nghĩa để tìm mô hình lặp lại.

### 6.2. Các mốc nên ghi cho mỗi bàn giao

Một bộ dữ liệu sự kiện có thể có cấu trúc:

| Trường | Ý nghĩa |
|---|---|
| `case_id`, `handoff_id` | Mã giao dịch và mã bàn giao cụ thể. |
| `from_role`, `to_role` | Vai trò/nhóm giao và nhận; có thể có hệ thống. |
| `ready_at` | Thời điểm đầu vào đạt điều kiện có thể chuyển. |
| `sent_at` | Thời điểm bên giao thực hiện chuyển/đẩy tác vụ. |
| `received_at` | Thời điểm tác vụ đã đến hàng đợi hoặc bên nhận xác nhận tiếp nhận. |
| `started_at` | Thời điểm bắt đầu xử lý chủ động. |
| `completed_at` | Thời điểm công việc được hoàn tất hoặc có quyết định. |
| `returned_at`, `return_reason` | Thời điểm và mã lý do trả lại, nếu có. |
| `status`, `owner`, `system_source` | Trạng thái, chủ trách nhiệm và nguồn bằng chứng. |
| `business_calendar`, `time_zone` | Bộ lịch làm việc và múi giờ dùng khi đo. |

Đừng coi `received_at` và `started_at` là một. Tác vụ đã vào hàng đợi nhưng người xử lý chưa mở là một trạng thái chờ đáng khảo sát. Đối với tích hợp tự động, sự kiện “API trả 200” cũng chưa chắc đồng nghĩa **giao dịch đã hạch toán thành công** ở hệ thống đích; cần xác định sự kiện nghiệp vụ hoàn tất.

## 7. Bộ chỉ số để nhìn thấy điểm nghẽn

Một ca riêng lẻ giúp giải thích quy trình, nhưng để ưu tiên cải tiến nên dùng số liệu theo **tập giao dịch có điều kiện tương đồng**.

| Chỉ số | Cách dùng | Cạm bẫy |
|---|---|---|
| **Lead time theo quy trình** | Đo từ sự kiện đầu đến sự kiện cuối được xác định. | Trộn đơn đã hoàn tất với đơn còn mở hoặc dùng mốc khác nhau. |
| **Thời gian chờ theo bàn giao** | Tìm vị trí phát sinh hàng đợi/chờ dữ liệu lớn. | Gộp thời gian nghỉ, chờ hợp lệ và chờ do lỗi thành một “lỗi phòng ban”. |
| **Trung vị (p50) và p90 thời gian chờ** | Nhìn ca điển hình và nhóm chậm; chia theo loại giao dịch. | Mẫu quá nhỏ hoặc bị loại bỏ những ca chưa hoàn tất. |
| **Tỷ lệ trả lại/làm lại** | Số lần hoặc số ca bị trả do đầu vào thiếu/sai so với số ca/bàn giao. | Không thống nhất mẫu số, đếm lặp một ca nhiều lần. |
| **Tỷ lệ đúng ngay lần đầu** (*first-time-right*) | Tỷ lệ công việc đạt điều kiện tiếp nhận mà không cần trả/sửa. | Không ghi nhận phản hồi ngoài email/chat nên số liệu bị đẹp giả. |
| **Số lượng đang chờ và tuổi tồn đọng** (*queue aging*) | Ưu tiên tác vụ chưa xử lý và cảnh báo trước hạn. | Chỉ đo ca đã kết thúc sẽ bỏ sót những ca tắc lâu nhất. |
| **Số lần bàn giao trên mỗi giao dịch** | Phát hiện vòng chuyển qua lại, chuyển tiếp không tạo giá trị. | Một quy trình có kiểm soát cần thiết vẫn có thể có nhiều bàn giao hợp lệ. |
| **Tỷ lệ đúng hạn theo quy tắc đã duyệt** | Kiểm tra dịch vụ nội bộ tại điểm bàn giao. | Chưa thống nhất lịch làm việc, điểm bắt đầu, loại ngoại lệ và trường hợp tạm dừng đồng hồ. |

Nên phân tổ theo **quy trình, loại chứng từ, chi nhánh, mức ưu tiên, khối lượng/giá trị, người/nhóm xử lý và thời kỳ**. Ví dụ, thời gian phê duyệt mua hàng vượt hạn mức thường khác yêu cầu mua thông thường; gộp cả hai có thể dẫn tới kết luận sai.

**Đối với ca chưa kết thúc:** tính tuổi tồn từ thời điểm hiện tại trừ mốc đang chờ, gắn cờ là **ca đang mở**. Không đưa chúng vào nhóm thời gian hoàn tất như thể đã kết thúc; nếu báo cáo thống kê cần ghi riêng cách xử lý ca chưa hoàn tất để tránh sai lệch.

### 7.1. Không đánh đồng tổng giờ công và thời gian giao dịch

Giả sử ba bộ phận mỗi bộ phận dùng 30 phút cho một giao dịch, nhưng họ làm song song trong 30 phút. **Tổng công sức là 90 phút-người**, còn **thời gian trôi có thể là 30 phút** nếu tất cả bắt đầu và kết thúc cùng lúc. Vì vậy:

- Đo hiệu suất giao dịch bằng các sự kiện đầu–cuối thực tế.
- Đo nhu cầu nhân lực bằng giờ công theo từng người.
- Khi đánh giá năng lực bộ phận, xem lượng việc vào, ra, đang chờ và lịch làm việc.

Nếu dòng công việc có tải tương đối ổn định, dữ liệu đầu vào/đầu ra nhất quán và giả định thích hợp, có thể dùng quan hệ định hướng của hàng đợi \(L\approx\lambda W\): số việc trung bình trong hệ thống gần bằng tốc độ hoàn tất trung bình nhân thời gian lưu trung bình. Không áp dụng máy móc khi quy trình đang tăng tồn bất thường, nhiều loại ca khác nhau hoặc thiếu dữ liệu về việc chưa xử lý.

## 8. Tìm nguyên nhân chờ đợi: dữ kiện trước, giả thuyết sau

Khoảng chờ lớn **là một tín hiệu**, chưa phải nguyên nhân gốc. Một đơn “chờ tài chính” có thể do dữ liệu khách sai, không có người được ủy quyền phê duyệt, xếp hàng công việc hoặc hệ thống không cập nhật trạng thái.

### 8.1. Phân nhóm nguyên nhân để điều tra

| Nhóm nguyên nhân | Biểu hiện quan sát được | Bằng chứng cần tìm |
|---|---|---|
| **Đầu vào không đủ/chất lượng dữ liệu kém** | Bên nhận trả hồ sơ, yêu cầu bổ sung mã hoặc chứng từ | Lý do trả lại, trường thiếu, lịch sử sửa, số vòng trả. |
| **Quy tắc, chính sách và cấp duyệt** | Tác vụ chờ chữ ký, ngưỡng duyệt chưa rõ, duyệt tuần tự không cần thiết | Ma trận quyền, quy tắc hiện hành, lịch vắng mặt, nhật ký phê duyệt. |
| **Năng lực và phân công** | Hàng đợi dài, người có quyền xử lý quá ít, công việc dồn cuối ngày | Số giao dịch đến/ra, lịch nhân sự, năng suất, tuổi tồn đọng. |
| **Bàn giao thiếu chủ trách nhiệm** | Tác vụ nằm trong hộp thư chung, “tưởng bộ phận khác làm” | Danh sách owner, quy tắc phân công, thông báo, hồ sơ leo thang. |
| **Hệ thống và tích hợp** | Phải tải file/chạy batch, trạng thái ở hai hệ thống lệch, giao dịch bị retry | Log tích hợp, thời điểm gửi/nhận, lỗi, retry, đối soát trạng thái. |
| **Thiết kế quy trình** | Một hồ sơ đi qua nhiều nhóm chỉ để kiểm tra lại cùng dữ liệu | Sơ đồ thực tế, mục đích từng bước, quy tắc kiểm soát, số lần nhập lại. |
| **Lịch vận hành và phụ thuộc bên ngoài** | Chờ nghỉ, chờ lịch xe, chờ ngân hàng/đối tác hoặc kỳ kiểm kê | Lịch làm việc, cam kết bên ngoài, thời điểm nhận thông tin và năng lực thay thế. |
| **Xung đột mục tiêu/KPI** | Bên giao thúc tốc độ, bên nhận ưu tiên kiểm soát; thiếu thỏa thuận tiêu chí nhận | KPI hai nhóm, chính sách ưu tiên, biên bản tranh chấp, quyết định quản trị. |

Mỗi nguyên nhân nên được ghi **mức độ bằng chứng**, ví dụ “nghi ngờ từ phỏng vấn”, “xác nhận bằng log 25 ca” hoặc “đã được chủ quy trình kiểm chứng”. Không đưa nhận định cá nhân thành sự thật chưa được xác nhận.

### 8.2. Phương pháp “5 lần hỏi tại sao” trên một tình huống

**Biểu hiện:** đơn bán thường chờ 2 ngày trước khi tài chính giải phóng.

1. **Vì sao chờ?** Tài chính yêu cầu bổ sung thông tin hạn mức khách hàng.
2. **Vì sao phải bổ sung?** Đơn bán thiếu mã khách hàng thống nhất và điều khoản thanh toán.
3. **Vì sao thiếu?** Bán hàng nhập theo bảng danh mục riêng, không đồng bộ với danh mục được kế toán sử dụng.
4. **Vì sao dùng danh mục riêng?** Hai bộ phận chưa thống nhất chủ sở hữu dữ liệu khách hàng và quy trình tạo/sửa mã.
5. **Vì sao chưa thống nhất?** Chưa có quy tắc quản trị dữ liệu chủ và người chịu trách nhiệm phê duyệt thay đổi.

Đây là **chuỗi giả thuyết minh họa**; không phải kết luận cho doanh nghiệp cụ thể. Phải đối chiếu với hồ sơ thực tế, tỷ lệ đơn thiếu mã, thời gian xử lý, nguồn danh mục và người quyết định.

Nếu được xác nhận, biện pháp chỉ “nhắc kế toán duyệt nhanh hơn” sẽ không xử lý gốc vấn đề. Thay vào đó, hướng cải tiến có thể là chuẩn hóa dữ liệu khách, quy định chủ dữ liệu, kiểm tra bắt buộc trước khi gửi và tích hợp danh mục.

**Dừng hỏi khi đã có nguyên nhân có thể kiểm chứng và có người chịu trách nhiệm xử lý**, thay vì cố đạt đúng năm câu “tại sao”. Một chậm trễ có thể có **nhiều nguyên nhân đồng thời**.

## 9. Phân biệt chờ hợp lệ, chờ có thể cải tiến và chờ cần giữ kiểm soát

Không phải thời gian chờ nào cũng nên xóa. Một số khoảng là điều kiện nghiệp vụ hoặc ràng buộc thực tế: chờ giao hàng, chờ xác nhận đối tác, thời gian kiểm soát chất lượng, xử lý thanh toán theo phiên ngân hàng hoặc quy định về cấp duyệt.

| Loại chờ | Ví dụ | Cách xử lý khi thiết kế TO-BE |
|---|---|---|
| **Chờ bắt buộc do điều kiện nghiệp vụ** | Hàng phải được kiểm nhận hoặc có phê duyệt hợp lệ trước khi thanh toán | Giữ kiểm soát, chuẩn hóa đầu vào và thời hạn; tạo khả năng theo dõi. |
| **Chờ do xếp hàng/phân công** | Hồ sơ đủ điều kiện nhưng chưa có ai mở xử lý | Định tuyến, phân công và theo dõi năng lực; có quy tắc leo thang. |
| **Chờ do thiếu/sai dữ liệu** | Bên nhận phải yêu cầu bổ sung chứng từ hoặc mã khách | Chuẩn hóa dữ liệu chủ, kiểm tra đầu vào, nêu rõ lý do trả lại. |
| **Chờ do cách truyền thông tin** | Chuyển file mỗi chiều hoặc gửi email hàng loạt cuối ngày | Xem khả năng workflow/tích hợp, cảnh báo và xác nhận đã nhận. |
| **Chờ do ngoại lệ thực sự** | Đơn vượt hạn mức cần người có thẩm quyền quyết định | Thiết kế luồng ngoại lệ có kiểm soát, ủy quyền hợp lệ và lưu vết. |

Một đề xuất “tự duyệt tất cả đơn để bỏ bước chờ” có thể rút thời gian nhưng vi phạm kiểm soát. Hướng đúng là xác định **ngưỡng phê duyệt, trường hợp được tự động, người có thẩm quyền, phân tách nhiệm vụ và nhật ký truy vết** trước khi thiết kế luồng ERP.

### 9.1. Phân biệt vấn đề về thời gian với vấn đề về chất lượng

Rút ngắn bàn giao không có ích nếu số hồ sơ trả lại tăng hoặc đối soát sai dữ liệu. Khi đánh giá cải tiến, xem ít nhất ba chiều:

- **Thời gian:** lead time, thời gian chờ từng điểm, tỷ lệ quá hạn.
- **Chất lượng:** tỷ lệ đủ hồ sơ lần đầu, sai lệch dữ liệu, lỗi nghiệp vụ và số lần làm lại.
- **Kiểm soát:** đúng thẩm quyền, lưu vết đầy đủ, không cấp quyền xung đột và có thể đối soát giao dịch.

Chỉ tối ưu một chiều dễ đẩy rủi ro sang bộ phận khác.

## 10. Chuyển phát hiện AS-IS thành yêu cầu ERP và fit-gap

Đối với mỗi điểm nghẽn xác nhận được, cần có **chuỗi truy vết**:

\[
\text{Bằng chứng AS-IS}
\;\rightarrow\;
\text{Nguyên nhân đã kiểm tra}
\;\rightarrow\;
\text{Yêu cầu TO-BE}
\;\rightarrow\;
\text{Giải pháp/fit-gap}
\;\rightarrow\;
\text{Kịch bản kiểm thử và tiêu chí nghiệm thu}
\]

Bảng minh họa cách chuyển phát hiện sang đầu ra dự án:

| Phát hiện AS-IS | Giả thuyết nguyên nhân cần xác minh | Yêu cầu TO-BE/ERP có thể đề xuất | Kiểm thử/đo sau cải tiến |
|---|---|---|---|
| Đơn bán bị trả nhiều lần vì thiếu dữ liệu khách | Không có danh mục chuẩn và kiểm tra đầu vào | Dữ liệu chủ khách thống nhất; trường bắt buộc; chủ dữ liệu và luồng tạo/sửa mã | Kiểm thử đơn thiếu/sai mã bị chặn đúng cách; giảm tỷ lệ trả lại theo mục tiêu được duyệt. |
| Hồ sơ mua đủ điều kiện nhưng chờ duyệt trong hộp thư chung | Chưa có người duyệt dự phòng và quy tắc phân công | Workflow gán theo vai trò, cấp duyệt và ủy quyền hợp lệ, có thông báo và theo dõi tồn đọng | UAT người duyệt chính vắng mặt, người được ủy quyền nhận tác vụ; lưu vết đúng. |
| Kho không thấy đơn đã giải phóng tín dụng | Tích hợp trạng thái theo batch và thiếu cảnh báo lỗi | Trạng thái nghiệp vụ chuẩn, sự kiện/tích hợp được hỗ trợ, theo dõi và xử lý lỗi đồng bộ | SIT kiểm tra thành công, mất kết nối, retry, không tạo giao dịch trùng; đối soát trạng thái hai hệ thống. |
| Kế toán phải nhập lại số nhận hàng | Không có liên kết đơn mua–phiếu nhận–hóa đơn | Liên kết tham chiếu và cơ chế đối chiếu theo quy trình đã duyệt | UAT hóa đơn đúng/sai số lượng, thiếu chứng từ và xử lý ngoại lệ. |
| Không ai xử lý đơn lỗi sau khi API trả về bất thường | Hàng đợi lỗi chưa có chủ hoặc cơ chế phân loại | Quy định nhóm tiếp nhận, dashboard tồn đọng, mã lỗi và leo thang | SIT/UAT giao dịch thất bại, tái xử lý và cảnh báo đến đúng nhóm. |

**Đề xuất TO-BE không mặc nhiên là tùy biến phần mềm.** Có thể cần chuẩn hóa quy trình, cấu hình tính năng sẵn có, sửa quy tắc dữ liệu, tích hợp, phân quyền hoặc huấn luyện người dùng. Mỗi phương án phải đánh giá lợi ích, chi phí, khả năng hỗ trợ và rủi ro nâng cấp trong bước fit-gap.

### 10.1. Gắn với kiểm thử liên phòng ban

Nếu một điểm bàn giao từng gây chờ, bài kiểm thử ERP phải đi qua **hai đầu** bàn giao. Ví dụ:

1. Bán hàng tạo đơn và đưa vào trạng thái chờ kiểm tra tín dụng.
2. Tài chính nhận tác vụ với đủ trường dữ liệu; người không có quyền không được duyệt.
3. Tài chính chấp thuận; kho nhìn thấy trạng thái đúng và nhận việc.
4. Mô phỏng mất kết nối trong lúc đồng bộ; hệ thống ghi lỗi, retry hoặc đưa vào hàng đợi có chủ, không tạo đơn trùng.
5. Kho xác nhận thiếu hàng; mua hàng nhận đúng số lượng, đơn vị tính và mã hàng.
6. Người có thẩm quyền phê duyệt theo ma trận quyền; dữ liệu và lịch sử quyết định được lưu.
7. Các bộ phận xác nhận hoàn tất theo **tiêu chí nghiệp vụ** thay vì chỉ nhìn từng màn hình hoạt động.

Dự án nên chạy **SIT (kiểm thử tích hợp hệ thống)** để xác minh luồng dữ liệu và trạng thái kỹ thuật; **UAT (kiểm thử chấp nhận người dùng)** để chủ quy trình xác nhận xử lý nghiệp vụ và ngoại lệ thực tế. Thời gian chờ và các chỉ số nền AS-IS là dữ liệu đối chiếu khi đánh giá hiệu quả, với điều kiện mốc đo tương thích.

## 11. Ưu tiên cải tiến và chỉ định người chịu trách nhiệm

Không thể xử lý mọi điểm chờ cùng một lúc. Lập danh sách các vấn đề đã xác nhận và chấm theo tiêu chí được các chủ quy trình thống nhất:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| **Tần suất** | Bao nhiêu giao dịch chịu ảnh hưởng trong một kỳ đo? |
| **Mức chờ và làm lại** | Chậm bao lâu, số vòng trả lại hoặc giờ công tăng bao nhiêu? |
| **Tác động kinh doanh** | Có gây trễ giao hàng, chậm thanh toán, sai tồn/công nợ, mất khách hay rủi ro kiểm soát không? |
| **Mức độ phụ thuộc** | Có chặn các quy trình hoặc hạng mục ERP khác không? |
| **Khả năng thực hiện** | Cần sửa quy tắc, dữ liệu, hệ thống, tổ chức hay nhiều bên; chi phí và thời gian nào? |
| **Rủi ro thay đổi** | Có ảnh hưởng phân quyền, phân tách nhiệm vụ, dữ liệu hoặc nghĩa vụ kiểm soát không? |

Có thể dùng ma trận tác động–công sức hoặc thang điểm có trọng số, nhưng **không để điểm số che một yêu cầu kiểm soát bắt buộc**. Những vấn đề nghiêm trọng về dữ liệu, quyền hay tuân thủ cần được đưa qua kênh quyết định phù hợp ngay cả khi số ca không lớn.

Tài liệu cho mỗi điểm nghẽn nên có:

- Mã phát hiện, quy trình và H-ID liên quan.
- Sự kiện và chỉ số nền, kỳ đo, cỡ mẫu, nguồn dữ liệu.
- Nguyên nhân được xác nhận hoặc giả thuyết còn mở.
- Hệ quả và mức ưu tiên.
- Chủ quy trình, người phân tích, nhóm hệ thống liên quan.
- Quyết định TO-BE/fit-gap, phụ thuộc và hạn xử lý.
- Kịch bản kiểm thử và tiêu chí nghiệm thu liên kết.
- Trạng thái: mới phát hiện / đang xác minh / đã quyết định / đang triển khai / đã xác minh hiệu quả.

## 12. Đầu ra khảo sát cần bàn giao cho dự án ERP

Sau khi khảo sát, không chỉ bàn giao một sơ đồ quy trình. Bộ đầu ra đủ dùng để thiết kế và lập kế hoạch triển khai thường gồm:

| Đầu ra | Nội dung tối thiểu | Người xác nhận phù hợp |
|---|---|---|
| **Bản đồ AS-IS liên phòng ban** | Làn vai trò/hệ thống, điểm bắt đầu/kết thúc, điều kiện rẽ nhánh, bước xử lý, hàng đợi, vòng trả lại | Chủ quy trình và đại diện các phòng ban liên quan |
| **Danh mục điểm bàn giao** | H-ID, bên giao/nhận, dữ liệu bắt buộc, điều kiện nhận, kết quả, chủ hàng đợi, kênh và ngoại lệ | Chủ quy trình hai đầu bàn giao |
| **Tập số liệu nền** | Case ID, dấu thời gian, nguồn, cách tính, phân tổ, mẫu có ca đang mở, tỷ lệ thiếu dữ liệu | Đội phân tích nghiệp vụ, chủ dữ liệu, chủ quy trình |
| **Danh sách nguyên nhân và bằng chứng** | Nhóm nguyên nhân, ví dụ, tần suất, mức tin cậy, tài liệu/log tham chiếu | Các chủ nghiệp vụ và người phụ trách hệ thống |
| **Danh mục vấn đề/fit-gap đầu vào** | Hiện trạng, yêu cầu TO-BE sơ bộ, ưu tiên, tác động, người quyết định | Quản lý dự án và chủ quy trình |
| **Danh sách rủi ro chuyển đổi** | Giao dịch mở, tích hợp cũ–mới, dữ liệu chủ, phân quyền và các khoảng chờ có thể phát sinh khi cutover | IT, chủ dữ liệu, nhóm chuyển đổi, chủ quy trình |
| **Khung kiểm thử bàn giao** | Các tình huống thuận lợi và ngoại lệ cần SIT/UAT, chủ xác nhận và bằng chứng mong đợi | Key user, IT/tích hợp, chủ quy trình |

### 12.1. Mẫu ghi nhận một điểm bàn giao

~~~text
Mã bàn giao: H2
Quy trình/nhánh: O2C - đơn đã giải phóng tín dụng
Bên giao: Tài chính
Bên nhận: Kho
Đối tượng: Đơn bán / dòng đơn, khóa định danh thống nhất
Điều kiện sẵn sàng: Đã có trạng thái tín dụng hợp lệ, địa chỉ giao và mã hàng
Kênh hiện trạng: Cập nhật ứng dụng A + gửi email cho kho
Sự kiện gửi: Trạng thái tài chính đổi sang "Được xử lý"
Sự kiện nhận: Nhiệm vụ xuất hiện trong hàng đợi kho / kho xác nhận đã nhận
Sự kiện bắt đầu: Người kho mở và bắt đầu kiểm tra tồn
Kết quả: Tồn khả dụng và hướng xử lý thiếu hàng
Ngoại lệ: Thiếu mã hàng, sai đơn vị tính, không tìm thấy đơn
Chủ hàng đợi: Trưởng bộ phận kho hoặc vai trò được chỉ định
Bằng chứng: Mã đơn, log ứng dụng, email mẫu, phỏng vấn hai đầu
Thời gian chờ: Cần thống kê theo mẫu và lịch đã chuẩn hóa
Nguyên nhân: Chưa xác minh
Đầu ra mong đợi: Quyết định TO-BE, kịch bản SIT/UAT
~~~

Đây là mẫu mô tả. Khi điền thực tế, không ghi “chưa xác minh” thành một kết luận chắc chắn và không tạo SLA mới khi chưa có quyết định của doanh nghiệp.

## 13. Những sai lầm thường gặp

**Sai lầm 1: Chỉ hỏi trưởng phòng về quy trình chuẩn.**  
Người xử lý trực tiếp có thể phải tìm file, gọi điện, đối chiếu dữ liệu hoặc làm lại những bước không nằm trên sơ đồ. Cần kết hợp phỏng vấn, quan sát và giao dịch thực tế.

**Sai lầm 2: Cho rằng người cuối cùng đang giữ chứng từ là nguyên nhân chậm.**  
Tác vụ có thể chưa đủ thông tin hoặc đang chờ phê duyệt từ phòng ban khác. Cần có dấu thời gian và trạng thái cho từng điểm.

**Sai lầm 3: Đo từ lúc gửi email đến lúc trả lời rồi gọi toàn bộ là thời gian xử lý.**  
Khoảng đó thường gồm thời gian chờ. Phải tách **nhận**, **bắt đầu**, **hoàn tất** và **trả lại** khi có dữ liệu.

**Sai lầm 4: So sánh số liệu đo theo thời gian trôi với SLA giờ làm việc.**  
Nếu không chuẩn hóa lịch và ngày nghỉ, một khoảng chờ qua cuối tuần có thể bị đánh giá sai. Nêu rõ hai phương pháp và cách tạm dừng đồng hồ.

**Sai lầm 5: Lấy trung bình rồi bỏ qua những ca treo lâu.**  
Các giao dịch đang mở và nhóm p90 có thể chứa rủi ro lớn nhất. Theo dõi tuổi tồn đọng và phân tổ dữ liệu.

**Sai lầm 6: Đổ lỗi cho cá nhân khi nguyên nhân là quy trình hoặc dữ liệu.**  
Một bộ phận có thể bị buộc giữ lại hồ sơ vì không có quy tắc, quyền hoặc dữ liệu đúng. Cần xác minh nguyên nhân ở cấp hệ thống.

**Sai lầm 7: Tự động hóa mũi tên chuyển việc mà không giải quyết điều kiện nhận.**  
Một API chuyển thiếu mã hàng nhanh hơn chỉ làm hồ sơ lỗi đến kho nhanh hơn. Thiết kế điều kiện, dữ liệu, ngoại lệ và trách nhiệm trước.

**Sai lầm 8: Bỏ bước phê duyệt để giảm chờ mà không đánh giá kiểm soát.**  
Phải hiểu mục đích kiểm soát, phân tách nhiệm vụ, thẩm quyền và khả năng truy vết trước khi thay đổi.

**Sai lầm 9: Chỉ kiểm thử từng phân hệ riêng biệt.**  
Lỗi thường nằm tại ranh giới trách nhiệm hoặc tích hợp; cần SIT/UAT chạy hết luồng và các tình huống lỗi/khôi phục.

## 14. Bài tập thực hành: đọc bảng chờ và đề xuất bước khảo sát

### Đề bài

Nhóm ERP đang khảo sát ba đơn hàng giả định. Mọi số đo dùng **phút thời gian trôi**, lấy từ các giao dịch đã hoàn tất và có mốc đầu/cuối thống nhất. Để đơn giản, mỗi ca có ba điểm chờ và phần thời gian xử lý chủ động; không có xử lý song song hoặc làm lại.

| Ca | Chờ bán hàng → tài chính | Chờ tài chính → kho | Chờ kho → phê duyệt bổ sung | Xử lý chủ động |
|---|---:|---:|---:|---:|
| DH-01 | 40 | 120 | 60 | 80 |
| DH-02 | 90 | 50 | 40 | 120 |
| DH-03 | 110 | 90 | 130 | 150 |

Yêu cầu:

1. Tính tổng thời gian chờ và lead time của từng ca.
2. Tính **tổng tỷ trọng chờ có trọng số theo thời gian** trên cả ba ca, không lấy trung bình tùy tiện của ba tỷ lệ.
3. Tính trung vị thời gian chờ **trên mỗi ca**.
4. Điểm bàn giao nào có tổng số phút chờ lớn nhất trong mẫu? Điều đó đã đủ để khẳng định nguyên nhân gốc chưa?
5. Đề xuất ít nhất **ba bằng chứng** cần thu tiếp trước khi quyết định thay đổi workflow ERP.

### Tự đối chiếu

Thời gian chờ từng ca:

- **DH-01:** \(40+120+60=220\) phút; lead time \(220+80=300\) phút.
- **DH-02:** \(90+50+40=180\) phút; lead time \(180+120=300\) phút.
- **DH-03:** \(110+90+130=330\) phút; lead time \(330+150=480\) phút.

Tổng thời gian chờ: \(220+180+330=730\) phút. Tổng thời gian xử lý chủ động: \(80+120+150=350\) phút. Tổng lead time: \(730+350=1.080\) phút.

\[
\text{Tỷ trọng chờ toàn mẫu}
=\frac{730}{1.080}\times100\%\approx67{,}6\%
\]

Trung vị thời gian chờ trên một ca: sắp \(180, 220, 330\), lấy **220 phút**.

Cộng từng điểm bàn giao:

| Điểm chờ | Tổng ba ca |
|---|---:|
| Bán hàng → tài chính | \(40+90+110=240\) phút |
| Tài chính → kho | \(120+50+90=260\) phút |
| Kho → phê duyệt bổ sung | \(60+40+130=230\) phút |

Trong ba ca, **tài chính → kho** có tổng chờ lớn nhất (**260 phút**). Tuy nhiên, mức chênh không lớn và mẫu chỉ gồm ba ca. Chưa thể kết luận kho là “bộ phận chậm nhất” hoặc biết nguyên nhân gốc. Ngoài ra, phải kiểm tra ba ca có cùng điều kiện tồn kho, mức ưu tiên và lịch làm việc hay không.

Bằng chứng cần thu có thể gồm: nhật ký `ready_at/received_at/started_at` của kho; số lượng đơn trong hàng đợi theo giờ; thời gian nghỉ/ca làm việc; mẫu hồ sơ thiếu thông tin và lý do bị trả; lịch phân công nhân sự; dữ liệu tích hợp trạng thái tài chính–kho; phỏng vấn hai đầu; số liệu từ nhiều đơn đủ hàng/thiếu hàng theo cùng cách đo.

**Khuyến nghị phân tích:** tiếp tục lấy mẫu đủ lớn, phân tổ theo loại đơn và trạng thái ngoại lệ, xác minh nguyên nhân, rồi đưa giải pháp qua fit-gap và kịch bản SIT/UAT. Không chốt tùy biến ERP chỉ từ bảng ba ca trên.

## 15. Checklist xác nhận chất lượng khảo sát hiện trạng

Trước khi kết thúc khảo sát và chuyển sang thiết kế TO-BE, hãy kiểm tra:

1. **Phạm vi và đơn vị giao dịch:** điểm đầu/cuối, case ID và các biến thể đã thống nhất chưa?
2. **Bản đồ AS-IS:** có đủ phòng ban, hệ thống, bước ngoài hệ thống và vòng trả lại không?
3. **Điểm bàn giao:** mỗi điểm có bên giao/nhận, chủ hàng đợi, đầu vào/đầu ra và điều kiện sẵn sàng chưa?
4. **Dấu thời gian:** đã phân biệt gửi, nhận, bắt đầu, kết thúc và trả lại chưa?
5. **Dữ liệu đo:** đã chuẩn hóa lịch, múi giờ, ca đang mở, ngày nghỉ và cách tính lead time/chờ chưa?
6. **Bằng chứng:** đã đối chiếu lời kể với giao dịch, log, chứng từ và quan sát thực tế chưa?
7. **Nguyên nhân:** đã tách dữ kiện với giả thuyết, xác nhận bằng bằng chứng và chỉ rõ mức độ tin cậy chưa?
8. **Kiểm soát:** thời gian chờ nào là bắt buộc; có nguy cơ bỏ phê duyệt hoặc phân quyền sai khi cải tiến không?
9. **Liên kết ERP:** vấn đề có được nối với dữ liệu chủ, workflow, tích hợp, quyền, fit-gap, SIT/UAT và cutover không?
10. **Người xác nhận:** chủ quy trình của các phòng ban có thống nhất hiện trạng và mốc quyết định cần thực hiện không?

## Ghi nhớ

**Điểm bàn giao** là nơi trách nhiệm đối với một giao dịch chuyển từ một vai trò hoặc hệ thống sang bên tiếp theo, kèm điều kiện nhận và dữ liệu cần thiết. Trong khảo sát hiện trạng ERP, phải quan sát cả **luồng công việc, luồng dữ liệu và luồng trách nhiệm**, xác định chính xác **sự kiện và thời gian** của mỗi bàn giao. Chậm trễ có thể đến từ hàng đợi, chất lượng dữ liệu, thiếu người chịu trách nhiệm, phê duyệt, quy tắc kiểm soát hoặc tích hợp; hãy phân biệt **biểu hiện** với **nguyên nhân đã được kiểm chứng**. Kết quả khảo sát chỉ thực sự hữu ích khi được chuyển thành quyết định TO-BE, yêu cầu fit-gap, kiểm thử liên phòng ban và tiêu chí nghiệm thu có người chịu trách nhiệm.
