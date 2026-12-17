# Xác định ranh giới giữa hệ thống SAP lõi với giải pháp hoặc hệ thống ngoài

## 1. Ranh giới hệ thống phải giải thích được trách nhiệm nghiệp vụ

Trong một doanh nghiệp, SAP S/4HANA có thể cùng hoạt động với hệ thống quản lý kho, hệ thống thực thi sản xuất, cổng mua hàng, ứng dụng bán hàng, ngân hàng và nền tảng báo cáo. Một quy trình có thể bắt đầu bên ngoài SAP, tạo chứng từ trong SAP rồi gửi kết quả sang hệ thống khác.

**Ranh giới hệ thống** mô tả hệ thống nào chịu trách nhiệm cho chức năng, dữ liệu, quyết định và trạng thái nào; thông tin đi qua điểm nối ra sao; kết quả được kiểm chứng ở đâu. Một sơ đồ chỉ có các hộp tên sản phẩm và mũi tên chưa đủ nếu không trả lời được các câu hỏi đó.

Trong **SAP_FUNCTIONAL**, mục tiêu là cấu hình và kiểm chứng các nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Khi quy trình vượt ranh giới lõi, functional vẫn cần truy được dữ liệu chủ, chứng từ và bút toán để xác định sai lệch. Không thể dừng điều tra chỉ vì thông điệp đã rời khỏi phân hệ của mình.

Sau bài này, người học có thể:

- Phân biệt ranh giới nghiệp vụ, dữ liệu, kỹ thuật và vận hành.
- Xác định nguồn dữ liệu có thẩm quyền theo đối tượng hoặc thuộc tính.
- Lập bản đồ quy trình đi qua SAP lõi và hệ thống ngoài.
- Mô tả nội dung bàn giao và trạng thái tại điểm tích hợp.
- Đối chiếu số liệu giữa các hệ thống mà không cộng trùng hoặc so sai phạm vi.

## 2. “Ngoài lõi” không đồng nghĩa “không phải SAP”

### 2.1. Xác định “lõi” trong phạm vi kiến trúc của dự án

Trong bài này, **SAP lõi** là hệ thống ERP được doanh nghiệp giao trách nhiệm ghi nhận và quản lý các nghiệp vụ trung tâm trong phạm vi triển khai, ví dụ SAP S/4HANA. Định nghĩa này phải được cụ thể hóa bằng hệ thống, edition, release, client hoặc tenant và phạm vi tổ chức.

Không có danh sách chức năng cố định áp dụng cho mọi dự án. Một nghiệp vụ kho hoặc hoạch định có thể nằm trong hệ thống ERP ở dự án này và nằm trong giải pháp riêng ở dự án khác. Phải kiểm tra kiến trúc thực tế trước khi vẽ ranh giới.

### 2.2. Giải pháp SAP cũng có thể nằm ngoài hệ thống ERP lõi

Một hệ thống riêng do SAP cung cấp vẫn có thể là hệ thống ngoài đối với ERP đang xét. Nhà cung cấp sản phẩm không quyết định ranh giới hệ thống.

SAP EWM là ví dụ cho thấy cần biết mô hình triển khai: có lựa chọn EWM nhúng trong SAP S/4HANA và EWM triển khai phi tập trung để tích hợp với hệ thống quản trị doanh nghiệp từ xa. Cách xác định ranh giới phải dựa trên mô hình thực tế. [SAP Help — Extended Warehouse Management](https://help.sap.com/docs/PRODUCT_ID/9832125c23154a179bfa1784cdc9577a/4ecb88b8b2422afee10000000a42189e.html).

Từ đó, không nên mặc định “EWM luôn là hệ thống ngoài”, cũng không mặc định “cùng thương hiệu SAP thì dùng chung dữ liệu và không cần đối chiếu”. Ngay trong một hệ thống kỹ thuật, các thành phần nghiệp vụ vẫn có trách nhiệm, trạng thái và điều kiện bàn giao cần làm rõ.

### 2.3. Một điểm truy cập chung không xóa ranh giới xử lý

Người dùng có thể mở nhiều ứng dụng từ cùng một trang hoặc đăng nhập một lần, nhưng các ứng dụng vẫn có nguồn dữ liệu, quyền và vòng đời giao dịch khác nhau. Giao diện liền mạch không chứng minh mọi bước được thực hiện trong một giao dịch kỹ thuật duy nhất.

Tương tự, nhìn thấy thông tin SAP trên một cổng web không chứng minh cổng đó là nơi có quyền sửa thông tin gốc. Cổng có thể chỉ đang hiển thị bản sao hoặc kết quả truy vấn.

## 3. Bốn lớp ranh giới cần ghi rõ

| Lớp ranh giới | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Chức năng nghiệp vụ | Hệ thống nào quyết định và thực hiện bước nào? | WMS điều phối vị trí và tác vụ kho; ERP ghi nhận nghiệp vụ theo thiết kế |
| Dữ liệu và thẩm quyền | Hệ thống nào tạo, sửa và xác nhận dữ liệu nào? | ERP quản lý đơn vị tính gốc; WMS quản lý thông tin vị trí kho trong phạm vi được giao |
| Ghi nhận và kỹ thuật | Khi nào có tác động bền vững, thông điệp đi bằng cách nào và kết quả được trả ra sao? | Đã tiếp nhận yêu cầu khác với đã tạo chứng từ vật tư |
| Vận hành và hỗ trợ | Ai theo dõi, xử lý lại, sửa sai và xác nhận phục hồi? | Vận hành theo dõi hàng chờ; functional và key user đối chiếu kết quả nghiệp vụ |

Các ví dụ trong bảng là phương án giả định, không phải phân công mặc định của mọi sản phẩm. Một bản đồ ranh giới phải ghi đủ lớp liên quan đến yêu cầu; không chỉ mô tả kết nối mạng.

### 3.1. Ranh giới nghiệp vụ

Hãy xác định sự kiện bắt đầu, sự kiện kết thúc và các quyết định bên trong quy trình. Ví dụ, “nhận hàng” có thể gồm nhận vật lý, kiểm đếm, kiểm tra chất lượng, ghi nhận tồn kho và chấp nhận hóa đơn. Các bước này không nhất thiết có cùng người thực hiện hoặc cùng hệ thống xử lý.

Nếu chỉ ghi một mũi tên “WMS gửi nhận hàng cho SAP”, người đọc chưa biết số lượng gửi là dự kiến giao, đã tới cổng hay đã được xác nhận nhập kho.

### 3.2. Ranh giới dữ liệu

Một đối tượng có thể xuất hiện trong nhiều hệ thống. Cần phân biệt bản ghi được quản lý có thẩm quyền với bản sao phục vụ sử dụng.

Ví dụ, sản phẩm có thông tin thương mại, kế hoạch, định giá và vị trí kho. Doanh nghiệp có thể giao mỗi nhóm thuộc tính cho một nguồn khác nhau. Câu “vật tư thuộc SAP” chưa đủ nếu WMS được quyền quản lý một số thuộc tính riêng.

### 3.3. Ranh giới ghi nhận

Không nên giả định toàn bộ chuỗi là một giao dịch duy nhất có thể tự hoàn tác đồng thời. Một hệ thống có thể hoàn tất trước khi hệ thống khác cập nhật.

Cần biết điểm nào làm phát sinh tác động nghiệp vụ, ví dụ tạo chứng từ vật tư, công nợ hoặc xác nhận sản xuất. Sau khi tác động đó hình thành, việc sửa hoặc đảo phải đi qua quy trình nghiệp vụ phù hợp, không chỉ xóa thông điệp trong hàng chờ.

### 3.4. Ranh giới vận hành

Một luồng tích hợp phải có người theo dõi từ đầu đến cuối. Có thể tách nhóm quản lý hệ thống nguồn, nền tảng tích hợp và SAP, nhưng cần một đầu mối điều phối khi chưa xác định được nguyên nhân.

“Gửi thành công sang nhóm khác” chưa đủ để đóng sự cố nếu người dùng vẫn chưa có kết quả nghiệp vụ hoặc số liệu chưa được giải thích.

## 4. Giao quyền dữ liệu theo đối tượng và vòng đời

### 4.1. Nguồn có thẩm quyền là gì?

**Nguồn có thẩm quyền**, thường được gọi là system of record trong một phạm vi, là nguồn được doanh nghiệp xác định để quản lý và xác nhận dữ liệu tương ứng. Phạm vi có thể là đối tượng, nhóm thuộc tính hoặc một giai đoạn vòng đời.

Không nhất thiết toàn doanh nghiệp có một nguồn duy nhất cho mọi dữ liệu. SAP cũng dùng ví dụ một hệ thống quản lý nhân sự là nguồn chính cho dữ liệu nhân sự, trong khi SAP S/4HANA chịu trách nhiệm cho dữ liệu tài chính. [SAP Learning — Analyzing the Integration Landscape](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/analyzing-the-integration-landscape_be289b91-9a49-4927-9114-fddad62f4e58).

### 4.2. Bảng quyền dữ liệu minh họa

| Dữ liệu hoặc sự kiện | Nguồn được giao quản lý trong phương án học tập | Hệ thống sử dụng | Quy tắc cần ghi |
|---|---|---|---|
| Mã vật tư, đơn vị tính cơ sở | ERP | WMS, MES, báo cáo | Hệ thống nhận không tự đổi mã hoặc tỷ lệ chuyển đổi |
| Vị trí và tác vụ trong kho | WMS | ERP nhận kết quả cần thiết | Phân biệt chi tiết kho với tồn theo phạm vi ERP |
| Đơn mua và dòng đơn | ERP | Cổng nhà cung cấp, WMS | Thay đổi số lượng hoặc trạng thái phải được truyền có kiểm soát |
| Thông báo dự kiến giao | Cổng nhà cung cấp | ERP hoặc WMS theo thiết kế | Đây là kế hoạch giao, chưa phải nhận hàng thực tế |
| Kết quả kiểm đếm tại kho | WMS hoặc người dùng kho được giao | ERP | Xác định điều kiện đủ để gửi kết quả nhận |
| Chứng từ kế toán | ERP trong phạm vi giả định | Báo cáo, hệ thống đối chiếu | Phân biệt chứng từ gốc với bản sao hiển thị |
| Thông tin cơ hội bán hàng | CRM theo phạm vi được giao | ERP khi hình thành giao dịch liên quan | Xác định điểm chuyển từ cơ hội sang giao dịch có nghĩa vụ nghiệp vụ |

Bảng trên minh họa cách ghi, không khẳng định mọi dự án phải chọn cùng nguồn. Nếu ERP được thay bằng một hệ thống quản lý dữ liệu chủ tập trung cho một nhóm thuộc tính, cần sửa bản đồ và cơ chế phân phối tương ứng.

### 4.3. Ngăn cập nhật hai chiều không rõ trách nhiệm

Nếu cả SAP và hệ thống ngoài đều được phép sửa cùng một thuộc tính, cần quy định điều kiện và cách xử lý xung đột. Nếu không, một lần đồng bộ có thể ghi đè thông tin đúng bằng bản sao cũ.

Hãy hỏi:

- Ai được yêu cầu thay đổi và ai được xác nhận nội dung?
- Hệ thống nào tạo phiên bản hoặc trạng thái có hiệu lực?
- Thay đổi truyền theo chiều nào, lúc nào?
- Nếu cùng sửa hoặc đến sai thứ tự, bên nhận xử lý ra sao?
- Có lưu được lịch sử và căn cứ của lần thay đổi không?

Không giải quyết quyền dữ liệu chỉ bằng quy tắc “bản tin tới sau thắng”. Thời điểm đến không chứng minh dữ liệu mới hơn hoặc có thẩm quyền hơn.

## 5. Lập bản đồ theo một quy trình đầu cuối

Một cách làm thực tế gồm sáu bước.

### Bước 1: Chọn quy trình và kết quả cuối

Ví dụ: mua vật tư, nhận tại kho do hệ thống ngoài quản lý, sau đó ghi nhận kết quả trong ERP và đối chiếu với hóa đơn theo phạm vi dự án.

Ghi rõ biến thể, đơn vị áp dụng, điểm bắt đầu và kết thúc. “Tích hợp kho” quá rộng để xác định trách nhiệm cụ thể.

### Bước 2: Liệt kê hệ thống và vai trò thực tế

Xác định tên, edition, release hoặc phiên bản, môi trường và người phụ trách. Bao gồm các thành phần trung gian khi chúng ảnh hưởng trạng thái và khả năng hỗ trợ.

Không cần đưa mọi công nghệ hạ tầng vào sơ đồ nghiệp vụ. Chỉ giữ các điểm cần để hiểu nơi xử lý, nơi giữ dữ liệu và nơi điều tra khi lỗi.

### Bước 3: Đặt từng chức năng vào đúng nơi

Với mỗi bước, nêu hệ thống thực hiện, người hoặc sự kiện kích hoạt, đầu vào, đầu ra và điều kiện hoàn tất. Nếu chưa biết, ghi thành vấn đề cần quyết định, không tự lấp bằng giả định.

### Bước 4: Gán nguồn dữ liệu và trạng thái

Đối tượng có thể đi qua nhiều hệ thống với mã khác nhau. Cần có ánh xạ và tham chiếu đủ để nối chuỗi. Trạng thái phải được định nghĩa theo ý nghĩa, không chỉ dịch nhãn từ một bên sang bên kia.

### Bước 5: Mô tả điểm bàn giao

Cho từng luồng thông tin, ghi sự kiện gửi, nội dung, điều kiện tiếp nhận, phản hồi, cách phát hiện thiếu hoặc trùng và ai xử lý khi không hoàn tất.

### Bước 6: Đặt tiêu chí đối chiếu và hỗ trợ

Xác định báo cáo hoặc bằng chứng nào chứng minh chuỗi đã hoàn tất. Đối chiếu phải bao gồm cả các sự kiện bị từ chối, đang chờ và đã đảo, thay vì chỉ đếm các bản tin thành công.

## 6. Ví dụ: nhà cung cấp, WMS và SAP lõi

### 6.1. Phương án nghiệp vụ giả định

ERP quản lý đơn mua, tồn kho theo phạm vi kế toán và chứng từ kế toán. Cổng nhà cung cấp nhận thông báo dự kiến giao. WMS quản lý tiếp nhận vật lý và tác vụ kho. Nền tảng tích hợp chuyển thông tin, ánh xạ và ghi trạng thái theo thiết kế.

```mermaid
flowchart LR
    A[Cổng nhà cung cấp] -->|Thông báo dự kiến giao| B[WMS]
    C[SAP ERP lõi] -->|Đơn mua và dữ liệu cần dùng| B
    B -->|Kết quả nhận được xác nhận| D[Nền tảng tích hợp]
    D -->|Yêu cầu ghi nhận| C
    C -->|Kết quả và tham chiếu chứng từ| D
    D -->|Trạng thái ghi nhận| B
    C --> E[Đối chiếu tồn, giá trị và công nợ khi phát sinh]
```

Sơ đồ cho biết chiều trao đổi, chưa thay cho đặc tả chi tiết. Đặc biệt, thông báo dự kiến giao khác kết quả nhận, còn kết quả tiếp nhận thông điệp khác chứng từ nghiệp vụ được tạo.

### 6.2. Mô tả ranh giới bằng bảng

| Bước | Hệ thống hoặc vai trò chính | Đầu ra cần bàn giao | Điều không được suy diễn |
|---|---|---|---|
| Tạo đơn mua | ERP, người dùng mua hàng | Đơn mua và dòng hợp lệ | Đơn mua không chứng minh hàng đã tới kho |
| Thông báo dự kiến giao | Cổng nhà cung cấp | Số lượng dự kiến, thời điểm và tham chiếu | Dự kiến giao không tự làm tăng tồn kho |
| Tiếp nhận vật lý và kiểm đếm | WMS, người dùng kho | Số lượng thực tế và kết quả kiểm tra trong phạm vi | Đã tới cổng không nhất thiết là đã đủ điều kiện nhận |
| Gửi kết quả được xác nhận | WMS và tích hợp | Sự kiện có khóa, dòng và tham chiếu | Gửi thành công không tự chứng minh ERP đã ghi nhận |
| Ghi nhận tại ERP | ERP theo quy tắc được thiết kế | Chứng từ, trạng thái và tác động liên quan | Có chứng từ không chứng minh mọi báo cáo ngoài đã cập nhật |
| Đối chiếu hoàn tất | Kho, kế toán và functional theo phân công | Sai lệch được giải thích, trạng thái liên kết đầy đủ | Tổng WMS và ERP không phải hai lượng tồn để cộng lại |

### 6.3. Bộ dữ kiện kiểm chứng

Tồn đầu của vật tư M là 100 đơn vị. Đơn mua có 40 đơn vị với giá 120.000 VND/đơn vị. Nhà cung cấp gửi thông báo dự kiến giao đủ 40 đơn vị, nhưng kho chỉ xác nhận thực nhận 38 đơn vị. Hai đơn vị còn lại chưa nhận; không có hàng trả và không có giao dịch khác.

Giả định 38 đơn vị được nhận có định giá vào tồn, giá trị nhận bằng 120.000 VND/đơn vị, không thuế, không phí phụ hoặc chênh lệch giá. Cần ghi nhận **một lần** cho sự kiện nhận RCV-038.

```text
Giá trị đơn mua = 40 × 120.000 = 4.800.000 VND
Giá trị nhận = 38 × 120.000 = 4.560.000 VND
Tồn cuối mong đợi = 100 + 38 = 138 đơn vị
Số lượng chưa nhận = 40 − 38 = 2 đơn vị
```

Theo giả định, bút toán nhận hàng khái quát là Nợ tồn kho 4.560.000 VND, Có tài khoản trung gian nhận hàng/hóa đơn 4.560.000 VND. Mã tài khoản và cách ghi nhận thực tế cần được xác nhận theo hệ thống. Bài chưa có dữ kiện hóa đơn, nên không suy ra công nợ nhà cung cấp đã tăng hoặc tài khoản trung gian đã được đối trừ.

### 6.4. Phân tích ba thời điểm

**Trước khi thông điệp nhận được xử lý:** WMS có thể đã xác nhận 38 đơn vị, còn ERP vẫn hiển thị tồn 100. Đây có thể là chênh lệch thời điểm trong một luồng chưa hoàn tất. Cần kiểm tra sự kiện đang chờ, thời hạn kỳ vọng và trạng thái xử lý; chưa kết luận hàng bị mất hoặc số liệu hỏng.

**Sau khi ERP ghi nhận:** ERP phải có tác động tăng 38 đơn vị và giá trị 4.560.000 VND theo giả định. WMS phải liên kết hoặc biết kết quả ghi nhận theo phương án. Nếu một báo cáo vẫn hiển thị số cũ, kiểm tra thời điểm làm mới và phạm vi báo cáo.

**Nếu nguồn gửi lại RCV-038:** Kết quả mong đợi vẫn là một lần nhận. Nếu thiết kế xử lý đúng, tồn vẫn là 138, không thành 176. Cần đối chiếu khóa sự kiện và chứng từ thực tế, không chỉ nhìn số lần truyền.

Không cộng tồn 138 trong WMS với tồn 138 trong ERP thành 276. Hai con số có thể là hai cách nhìn cùng lượng hàng; phải xác định phạm vi, loại tồn và thời điểm trước khi so sánh.

## 7. Nội dung tối thiểu của một điểm tích hợp

Mỗi điểm nối nên có đặc tả nghiệp vụ đủ để nhóm kỹ thuật và vận hành hiểu cùng một hành vi.

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Điểm nối phục vụ kết quả nghiệp vụ nào? |
| Nguồn và đích | Ai gửi, ai tiếp nhận và thành phần trung gian nào có trách nhiệm? |
| Sự kiện kích hoạt | Gửi khi tạo, khi xác nhận, theo lịch hay theo yêu cầu? |
| Đối tượng và khóa | Làm sao nhận diện duy nhất sự kiện, dòng và chứng từ? |
| Trường và ý nghĩa | Số lượng là dự kiến hay thực tế; ngày là ngày nào; mã thuộc hệ thống nào? |
| Nguồn dữ liệu | Ai có quyền sửa và phiên bản nào có hiệu lực? |
| Kết quả | Khi nào chỉ tiếp nhận, khi nào đã hoàn tất nghiệp vụ? |
| Thứ tự | Dữ liệu chủ hoặc chứng từ nào phải có trước? |
| Trùng và gửi lại | Cùng khóa có tạo thêm tác động không; nội dung khác cùng khóa xử lý thế nào? |
| Đảo và điều chỉnh | Dùng tham chiếu nào; ai quyết định; hệ thống nhận kiểm tra gì? |
| Giám sát | Tìm trạng thái và chứng từ bằng khóa nào? |
| Đối chiếu | So sánh cái gì, vào lúc nào và ai xác nhận? |

Đối với SAP, cần tra API hoặc kịch bản tích hợp theo đúng sản phẩm và release. SAP Business Accelerator Hub là một điểm tra cứu các API và tài liệu liên quan; việc có tên API không thay cho kiểm tra khả năng và điều kiện sử dụng. [SAP Help — APIs on SAP Business Accelerator Hub](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/LATEST/en-US/1e60f14bdc224c2c975c8fa8bcfd7f3f.html).

Không dùng thao tác ghi trực tiếp vào bảng dữ liệu như một phương án chức năng thay thế cho việc xác định nghiệp vụ và giao diện được hỗ trợ. Cần bảo toàn các kiểm tra, quan hệ chứng từ và dấu vết của ứng dụng.

## 8. Phân biệt lệnh, sự kiện, truy vấn và phản hồi

Một mũi tên mang ý nghĩa khác nhau sẽ tạo trách nhiệm khác nhau.

| Dạng trao đổi | Ý nghĩa nghiệp vụ | Ví dụ học tập |
|---|---|---|
| Lệnh hoặc yêu cầu xử lý | Đề nghị bên nhận thực hiện hành động; có thể bị từ chối | Yêu cầu ghi nhận 38 đơn vị nhận hàng |
| Sự kiện | Thông báo một việc đã xảy ra trong phạm vi nguồn | WMS đã xác nhận kiểm đếm 38 đơn vị |
| Truy vấn | Đọc thông tin tại thời điểm yêu cầu | Hỏi trạng thái đơn mua hoặc kết quả một sự kiện |
| Phản hồi | Trả kết quả cho một yêu cầu | Có chứng từ, lỗi nghiệp vụ hoặc chỉ mới tiếp nhận |

Việc gọi một thông điệp là “sự kiện” không làm mất nhu cầu quyết định cách ERP phản ứng. ERP có thể cần kiểm tra và từ chối ghi nhận nếu điều kiện chưa đủ.

### Đồng bộ và bất đồng bộ

Trao đổi đồng bộ thường trả phản hồi trong cùng lần gọi; trao đổi bất đồng bộ có thể ghi nhận tiếp nhận trước rồi xử lý sau. Nên mô tả trạng thái theo đúng hợp đồng của dịch vụ đang dùng, không suy chỉ từ tên giao thức. [SAP Learning — Connectivity Concepts](https://learning.sap.com/courses/administering-sap-integration-suite/understanding-basic-connectivity-concepts_c30b65a0-eb7f-413f-85d8-d6fbc09e7b95).

Một mã thành công ở tầng truyền tải có thể chỉ chứng minh thông điệp đã đến nơi. Functional phải xác định bằng chứng nào chứng minh nghiệp vụ hoàn tất. Khi mất phản hồi, trạng thái có thể chưa xác định; không tự coi giao dịch chưa được ghi nhận.

### Kiểm soát trùng phải xét toàn chuỗi

Cần thống nhất khóa sự kiện, nội dung khi gửi lại và cách tra chứng từ đã tạo. Một cơ chế chống trùng tại nền tảng tích hợp không tự bảo đảm mọi hệ thống nhận chỉ có một tác động, đặc biệt khi có lỗi thời gian chờ. Tài liệu SAP cũng nêu giới hạn này đối với Idempotent Process Call. [SAP Help — Idempotent Process Call](https://help.sap.com/docs/cloud-integration/sap-cloud-integration/define-idempotent-process-call).

Trong ví dụ RCV-038, không nên đổi khóa rồi gửi lại chỉ vì lần trước không có phản hồi. Phải đối chiếu xem ERP đã có chứng từ hay chưa và thực hiện theo quy trình xử lý lại được thiết kế.

## 9. Đối chiếu giữa các hệ thống bằng cùng ngữ nghĩa

Một phép đối chiếu đáng tin cậy cần xác định tối thiểu:

- Đúng đối tượng và ánh xạ mã giữa hai bên.
- Cùng phạm vi tổ chức hoặc quy tắc quy đổi phạm vi.
- Cùng đơn vị tính và cách chuyển đổi.
- Cùng loại trạng thái, ví dụ đã xác nhận so với đã ghi nhận.
- Cùng mốc thời gian và quy tắc chọn ngày.
- Cách xử lý sự kiện đang chờ, lỗi, trùng, đảo hoặc điều chỉnh.
- Cùng định nghĩa giá trị và tiền tệ khi so số tiền.

### 9.1. Phân biệt chênh lệch thời điểm với sai dữ liệu

Nếu WMS đã xác nhận nhưng ERP chưa xử lý, cần theo dõi độ trễ và hàng chờ theo thời hạn của quy trình. Nếu ERP đã xử lý sai số lượng, đó là vấn đề khác: cần truy thông điệp, ánh xạ, dữ liệu và chứng từ.

Không nên dùng mọi chênh lệch như lý do để tạo điều chỉnh tồn kho. Điều chỉnh trước khi xác định nguyên nhân có thể che một giao dịch đang chờ và tạo sai lệch mới khi nó được xử lý sau đó.

### 9.2. Đối chiếu theo cả sự kiện và giá trị

Đếm 100 bản tin thành công không chứng minh có 100 nghiệp vụ đúng, vì một nghiệp vụ có thể truyền nhiều lần hoặc một bản tin chứa nhiều dòng. Nên đối chiếu theo khóa sự kiện, dòng và tham chiếu chứng từ; sau đó tổng hợp số lượng và giá trị theo quy tắc đã xác định.

Với ví dụ nhận hàng, có thể lập bảng:

| Khóa nguồn | Số lượng được xác nhận | Trạng thái ERP | Tham chiếu chứng từ | Số lượng ghi nhận ròng | Kết luận |
|---|---:|---|---|---:|---|
| RCV-038 | 38 | Đã ghi nhận | Tham chiếu thực tế sau xử lý | 38 | Khớp theo giả định |
| RCV-038 gửi lại | 38 | Bản sao của sự kiện đã xử lý | Nối về kết quả đã có | Không tạo thêm | Đúng nếu không có chứng từ bổ sung |

“Ròng” ở đây phải được định nghĩa gồm những chứng từ gốc và đảo nào. Không chỉ cộng tất cả các dòng có cùng mã vật tư trong một báo cáo rộng hơn.

## 10. Những ranh giới khác cần được kiểm tra

### 10.1. Bán hàng và CRM

CRM có thể quản lý hoạt động tiếp cận, cơ hội và trao đổi với khách; ERP có thể ghi nhận đơn bán, giao hàng, hóa đơn và công nợ theo phương án. Tuy nhiên, nơi tạo đơn, xác định giá hoặc xác nhận khả dụng phụ thuộc thiết kế.

Cần chỉ rõ thông tin nào chỉ là dự kiến, thông tin nào đã cam kết và hệ thống nào có quyền xác nhận thay đổi. Giá hiển thị tại CRM có thể là dữ liệu truy vấn hoặc bản sao; phải xác định khi nào được tính lại và ai quyết định giá có hiệu lực.

### 10.2. Sản xuất và MES

MES hoặc giải pháp thực thi sản xuất có thể điều phối công việc tại hiện trường và thu thập dữ liệu thực hiện; ERP quản lý các phần kế hoạch, vật tư và chi phí theo phạm vi được giao. SAP có các kịch bản chuyển lệnh từ SAP S/4HANA sang SAP Digital Manufacturing và phản hồi kết quả thực hiện. [SAP Learning — Orders and Confirmations Between Systems](https://learning.sap.com/courses/applying-business-processes-in-manufacturing-operations-and-shopfloor-execution/integrating-orders-confirmations-and-backward-scheduling-between-systems_deae5466-a554-4bfd-88aa-9ee3d191c89b).

Functional cần tách xác nhận công đoạn, tiêu hao nguyên liệu và nhập sản phẩm. Nếu một xác nhận tự kích hoạt tiêu hao theo thiết lập, đồng thời MES còn gửi yêu cầu tiêu hao riêng cho cùng phần lượng, cần kiểm tra nguy cơ ghi nhận hai lần. Không mặc định mọi kịch bản có cùng cách xử lý.

### 10.3. Thanh toán và ngân hàng

Tạo đề xuất, tạo lệnh, gửi ngân hàng, được ngân hàng chấp nhận và có dòng sao kê là các sự kiện khác nhau. Ranh giới cần mô tả ai xác nhận kết quả ở từng bước và khi nào số liệu được ghi nhận hoặc đối chiếu theo quy trình.

Không kết luận khoản thanh toán hoàn tất chỉ vì một tệp đã gửi thành công. Phải dựa vào trạng thái và chứng từ được thiết kế cho phương án thực tế.

### 10.4. Báo cáo và kho dữ liệu

Một nền tảng báo cáo có thể giữ bản sao phục vụ phân tích. Cần biết thời điểm cập nhật, biến đổi dữ liệu và định nghĩa chỉ tiêu trước khi đối chiếu với ERP.

Nếu báo cáo ngoài dùng số liệu cuối ngày nhưng ERP hiển thị giao dịch hiện tại, hai con số khác nhau có thể có giải thích hợp lệ. Ngược lại, độ trễ không phải lý do bỏ qua một chênh lệch đã vượt thời hạn hoặc không có sự kiện tương ứng.

## 11. Thiết kế kiểm thử và phân công khi vượt ranh giới

Bộ kiểm thử nên có luồng thành công và những tình huống chứng minh điểm nối có thể vận hành.

| Ca kiểm thử | Mục đích | Bằng chứng trọng tâm |
|---|---|---|
| Dữ liệu chủ chưa tới trước giao dịch | Kiểm tra phụ thuộc và cách xử lý lỗi | Không ghi nhận sai; có người xử lý dữ liệu |
| Giao dịch hợp lệ | Chứng minh kết quả đầu cuối | Khóa nguồn, chứng từ, số lượng và giá trị liên quan |
| Gửi lại cùng sự kiện | Chứng minh không ghi trùng | Một tác động nghiệp vụ, liên kết kết quả đã có |
| Cùng khóa nhưng khác nội dung | Kiểm tra xung đột | Không âm thầm ghi đè hoặc tạo sai nghiệp vụ |
| Thông điệp đến sai thứ tự | Kiểm tra điều kiện và trạng thái | Hành vi đúng quy tắc, có cách tiếp tục khi đủ điều kiện |
| Mất phản hồi | Kiểm tra trạng thái chưa xác định | Tra được kết quả trước quyết định gửi lại |
| Đảo hoặc điều chỉnh | Kiểm tra vòng đời liên kết | Có tham chiếu gốc, số lượng và giá trị ròng đúng |
| Một hệ thống tạm dừng | Kiểm tra hàng chờ và phục hồi | Không mất sự kiện; mở lại không tạo tác động trùng |
| Báo cáo cập nhật chậm | Kiểm tra cách giải thích số liệu | Xác định đúng mốc và trạng thái nguồn |

Functional xác định kết quả nghiệp vụ và đối chiếu. Nhóm tích hợp và phát triển xây dựng cơ chế, hỗ trợ truy vết. Vận hành giám sát và thực hiện xử lý theo quyền. Chủ dữ liệu xác nhận nội dung dữ liệu thuộc phạm vi mình; chủ quy trình quyết định ngoại lệ và nghiệm thu trong thẩm quyền.

Cần có người điều phối cho trường hợp chưa biết lỗi thuộc bên nào. Sau khi có bằng chứng, có thể chuyển nhóm xử lý, nhưng trách nhiệm theo dõi và xác nhận kết quả không được bỏ trống.

## 12. Bài tập thực hành

### Đề bài

Sử dụng tình huống nhận hàng ở mục 6. ERP có tồn đầu 100 đơn vị vật tư M. Đơn mua 40 đơn vị, đơn giá 120.000 VND. Cổng nhà cung cấp báo dự kiến giao 40; WMS xác nhận nhận 38. Không có giao dịch khác, không thuế, không phí phụ hoặc chênh lệch giá. Không có dữ kiện hóa đơn.

Có ba quan sát:

1. WMS đã xác nhận 38 nhưng báo cáo ERP vẫn là 100.
2. Sau đó, ERP có chứng từ nhận 38 và tồn 138. Nền tảng tích hợp báo mất phản hồi.
3. Một nhân viên đề nghị tạo khóa mới để gửi lại, vì cho rằng “thông điệp lỗi thì SAP chưa nhận”.

Hãy thực hiện:

- Vẽ ranh giới chức năng và dữ liệu giữa các hệ thống.
- Giải thích điều gì có thể kết luận tại từng quan sát.
- Nêu bằng chứng cần trước khi quyết định gửi lại.
- Tính số lượng và giá trị đúng sau một lần nhận.
- Nêu tác động nếu yêu cầu mới bị ghi nhận thêm một lần 38.
- Xác định ai phối hợp điều tra và ai có quyền quyết định sửa sai nghiệp vụ.

### Gợi ý tự đối chiếu

**Về ranh giới:** Cổng cung cấp thông báo dự kiến; WMS xác nhận kết quả nhận theo phạm vi được giao; tích hợp chuyển và theo dõi; ERP ghi nhận chứng từ và tác động tồn, giá trị theo giả định. Nguồn quản lý dữ liệu vật tư và ánh xạ phải được xác định riêng.

**Quan sát 1:** Chưa đủ kết luận lỗi dữ liệu. Có thể thông điệp đang chờ, bị từ chối hoặc báo cáo chưa cập nhật. Cần kiểm tra khóa RCV-038, trạng thái, chứng từ và mốc báo cáo.

**Quan sát 2:** Đã có bằng chứng ERP ghi nhận 38. Mất phản hồi không xóa tác động đó. Cần liên kết lại kết quả theo quy trình được thiết kế và xác nhận không còn tác động khác.

**Quan sát 3:** Lý do gửi lại chưa hợp lệ. Đổi khóa có thể biến một lần gửi lại thành một yêu cầu nghiệp vụ mới. Cần kiểm tra hợp đồng khóa, cơ chế chống trùng và quy trình xử lý kết quả chưa xác định trước khi thao tác.

**Số liệu đúng:** Một lần nhận 38 tạo giá trị 38 × 120.000 = 4.560.000 VND; tồn cuối là 138. Hai đơn vị chưa nhận không làm tăng tồn. Không có căn cứ kết luận công nợ hoặc hóa đơn đã được ghi nhận.

**Nếu ghi thêm 38:** Tồn sẽ thành 100 + 38 + 38 = 176 đơn vị, cao hơn kết quả đúng 38 đơn vị. Tổng giá trị nhận bị ghi thành 9.120.000 VND, cao hơn 4.560.000 VND theo các giả định. Đây là tình huống cần điều tra và sửa theo quy trình, không chỉ đánh dấu bản tin là lỗi.

**Về phối hợp:** Vận hành điều phối và thu thập trạng thái; tích hợp hoặc phát triển kiểm tra lần gửi và liên kết; functional cùng kho, kế toán đối chiếu chứng từ và tác động. Người có thẩm quyền nghiệp vụ quyết định cách sửa hoặc đảo trong phạm vi; nhóm kỹ thuật không tự chọn cách điều chỉnh kế toán.

## 13. Sản phẩm bàn giao sau khi xác định ranh giới

Một bộ tài liệu gọn nhưng đủ dùng nên gồm sơ đồ hệ thống và luồng, bảng chức năng theo hệ thống, bảng nguồn dữ liệu có thẩm quyền, danh sách điểm tích hợp, tiêu chí đối chiếu và phân công hỗ trợ. Những điều chưa quyết định phải có người phụ trách và thời hạn làm rõ.

Người tiếp nhận cần truy được một sự kiện từ nguồn, qua điểm tích hợp, đến chứng từ và tác động trong SAP; đồng thời biết ai quyết định khi dữ liệu xung đột hoặc xử lý không hoàn tất. Khi đó, ranh giới hệ thống trở thành căn cứ để thiết kế, kiểm thử và vận hành quy trình đầu cuối.
