# Lab đối chiếu cùng kịch bản với SAP hoặc Dynamics: đúng edition, đúng bằng chứng, rõ phần chưa kiểm chứng

## 1. Mục tiêu và vị trí của bài thực hành

Trong dịch vụ **ERP_IMPLEMENTATION**, tổ chức lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu rồi chuyển sang vận hành. Giai đoạn đánh giá nền tảng ERP là nơi các mô tả như “có quản lý mua hàng”, “có đối chiếu hóa đơn” hoặc “hỗ trợ nhiều kho” cần được chuyển thành **bằng chứng kiểm chứng được**.

Bài lab thuộc chương **Lab và đối chứng**, tập trung vào phương pháp lấy **cùng một kịch bản nghiệp vụ** rồi đối chiếu trên **SAP hoặc Microsoft Dynamics**. Người học có thể sử dụng sandbox được cấp quyền hoặc tài liệu chính thức **đúng sản phẩm, edition, phiên bản và cấu hình liên quan**. Phải ghi rõ phần nào đã thao tác, phần nào mới có tài liệu mô tả, phần nào chưa được chứng minh.

Mục tiêu cụ thể:

1. Khóa một bộ dữ kiện và các tiêu chí kỳ vọng chung trước khi mở hệ thống.
2. Phân biệt họ sản phẩm với **edition/deployment/version** cụ thể để không gộp sai kết luận.
3. Thực hiện cùng điểm kiểm tra **PO-08 → GR-81 → IV-81** và lưu bằng chứng có khả năng truy vết.
4. Đọc tài liệu đúng phạm vi khi không có sandbox, nêu chính xác giới hạn bằng chứng.
5. Lập ma trận đối chứng có trạng thái **đã quan sát, chỉ có tài liệu, chưa kiểm chứng, không áp dụng**.
6. Rút ra câu hỏi fit-gap, cấu hình, kiểm thử tích hợp và điều kiện cần xác minh tiếp trong triển khai ERP.

**Ranh giới của bài:** không mặc định rằng mọi edition SAP hoặc Dynamics hỗ trợ một chức năng theo cùng cách; cũng không khẳng định đã chạy thử hệ thống thật khi chưa có quyền truy cập và bằng chứng. Các tên trường, nút, ứng dụng hay đường dẫn thao tác chỉ được ghi là **kết quả quan sát** sau khi đã kiểm tra trên edition cụ thể.

## 2. Vì sao “so SAP với Dynamics” chưa phải là một phép so hợp lệ?

Tên hãng hoặc họ sản phẩm **không đủ** để xác định hành vi của quy trình mua hàng. Cần khóa **đơn vị so sánh** trước:

| Nhóm thông tin | Ví dụ phạm vi cần phân biệt | Câu hỏi xác minh |
|---|---|---|
| **Sản phẩm** | SAP S/4HANA; Microsoft Dynamics 365 Finance và Supply Chain Management; Microsoft Dynamics 365 Business Central. | Đang đánh giá chính xác sản phẩm/module nào? Không gộp hai sản phẩm Dynamics khác nhau. |
| **Edition/deployment** | Public cloud, private cloud/on-premises hoặc mô hình cung cấp thực tế mà nhà bán đề xuất. | Chức năng hay ứng dụng được mô tả có tồn tại trong edition này không? |
| **Release và thời điểm** | Mã release/build, cập nhật đã áp dụng tại ngày lab. | Tài liệu đang viết cho release nào? Hệ thống thử có cùng release? |
| **Phân hệ và giấy phép** | Mua sắm, quản lý tồn kho, tài chính/AP, quản lý kho, tích hợp. | Có đủ module/entitlement để chạy đường đi đã chọn không? |
| **Cấu hình** | Chính sách hóa đơn theo hàng đã nhận, kho, pháp nhân, dung sai, duyệt PO, phân quyền. | Thao tác thành công/thất bại là do chức năng hay do cấu hình hiện tại? |
| **Địa phương hóa** | Ngôn ngữ, tiền tệ, quy định kế toán/thuế và mẫu chứng từ theo quốc gia. | Tính năng có áp dụng trong localization được đề xuất không? |
| **Vai trò người dùng** | Người mua, thủ kho, kế toán AP, người duyệt. | Thao tác không xuất hiện là do quyền hay vì chức năng không có? |

**SAP S/4HANA** và **Dynamics 365 Finance/SCM** thường được nêu trong các bài đánh giá ERP doanh nghiệp; **Dynamics 365 Business Central** là một phạm vi sản phẩm khác và phải có hàng đối chứng riêng nếu được chọn. Đừng suy ra kết luận về Finance/SCM từ tài liệu Business Central, hoặc từ một edition SAP sang edition khác.

Trong bảng sau chỉ ghi **ví dụ tên để người học nhận diện phạm vi**, không phải kết quả kiểm tra tính năng:

| Mã cấu hình so sánh | Thông tin phải được điền khi thực hiện |
|---|---|
| **SAP-A** | Tên sản phẩm và edition chính xác, release/build, module, vùng triển khai, URL tài liệu/revision, môi trường thử và loại quyền truy cập. |
| **DYN-A** | Sản phẩm Dynamics cụ thể (Finance/SCM hay Business Central), release/build, module, khu vực, URL tài liệu/revision, môi trường thử và loại quyền truy cập. |
| **BASE-A** | Nền tảng tham chiếu trước đó nếu có (ví dụ Odoo/ERPNext), phiên bản, cấu hình và những bước **đã thực sự chạy**. |

Nếu bài lab chỉ chọn **một** nền tảng trong SAP hoặc Dynamics thì ghi rõ nền tảng được chọn và giữ các bên còn lại ở trạng thái **chưa thử**. Không cần có đủ cả hai hệ thống mới được làm bài.

## 3. Dữ kiện chuẩn của ca thương mại TM-08

**Nguồn dữ liệu thực hành:** tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**, nhánh **thuong-mai**. Bài này chỉ dùng đoạn liên quan trực tiếp tới điểm dừng so sánh **GR-81**; các nhánh độc lập khác của bộ tình huống không cộng vào số liệu đang đối chứng.

### 3.1. Phạm vi và chứng từ

| Thuộc tính | Giá trị cố định của bài |
|---|---|
| Công ty / kho / thời kỳ | **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam. |
| Thời điểm khóa sổ của tình huống tổng | **23:59 ngày 30/06/2026**. Điểm đối chứng chính dừng ở ngày 04/06. |
| Hàng hóa / đơn vị tính | **HH-08**, đơn vị **chiếc**, giá mua ban đầu **100.000 đồng/chiếc**. |
| Nhà cung cấp hợp lệ | **NCC-08**, mã đăng ký mẫu **DK08**, tài khoản thử **TK08**, tổ chức mua **M01**. |
| Yêu cầu mua | **PR-08**, duyệt ngày **01/06/2026**, số lượng **100 chiếc**. |
| Đơn mua | **PO-08**, lập ngày **02/06/2026**, **100 chiếc × 100.000 = 10.000.000 đồng**. |
| Lịch giao | Đợt đầu hạn **04/06**, đợt hai hạn **06/06**. |
| Lần nhận đầu | **GR-81**, ngày **04/06**, nhận **60 chiếc** đạt chất lượng, lô **L8**, kiện **HU-81**, vị trí **A01** tại K01. |
| Hóa đơn lần nhận đầu | **IV-81**, chấp nhận **6.000.000 đồng**, **chưa thanh toán**. |
| Quy tắc đối chứng | **Lập hóa đơn theo hàng đã nhận**; chỉ xét số nhận thực tế ở điểm GR-81, không lấy toàn số PO làm căn cứ. |
| Quy ước tài chính | VND; ca chính giả định **thuế, chiết khấu và chênh lệch tỷ giá bằng 0**. |
| Tồn và công nợ đầu ca chính | Tồn đầu, phải thu và phải trả của ca chính **bằng 0**. |

Thông tin về dữ liệu nhà cung cấp **NCC-88** có cùng **DK08** nhưng tài khoản khác chỉ phục vụ **nhánh kiểm tra master data riêng** khi cần; không được âm thầm thay NCC-08 trong phép so PO-08/GR-81.

### 3.2. Điểm dừng GR-81 và các con số phải khớp

Ngay sau lần nhận ngày **04/06**, trước đợt giao tiếp theo:

| Chỉ số nghiệp vụ | Phép tính | Kết quả kỳ vọng |
|---|---|---:|
| Số lượng đặt theo PO-08 | Đơn mua đã duyệt | **100 chiếc** |
| Giá trị PO-08 | 100 × 100.000 | **10.000.000 đồng** |
| Số lượng đã nhận ròng | GR-81 | **60 chiếc** |
| Giá trị hàng đã nhận | 60 × 100.000 | **6.000.000 đồng** |
| Số lượng còn mở để nhận | 100 − 60 | **40 chiếc** |
| Giá trị còn mở để nhận | 40 × 100.000 | **4.000.000 đồng** |
| Số lượng đủ điều kiện đối chiếu hóa đơn tại GR-81 | 60 − 0 đã lập hóa đơn trước đó | **60 chiếc** |
| Giá trị đủ điều kiện lập hóa đơn | 60 × 100.000 | **6.000.000 đồng** |
| Hóa đơn IV-81 hợp lệ của lần nhận đầu | Theo dữ kiện đã chấp nhận | **6.000.000 đồng** |
| Số công nợ IV-81 còn chưa thanh toán tại thời điểm này | 6.000.000 − 0 đã chi | **6.000.000 đồng** |

Các chỉ số trên là **kỳ vọng nghiệp vụ của ca TM-08**, **chưa phải kết quả của SAP hay Dynamics**. Tại mốc trước khi ghi IV-81, chỉ kết luận **đủ điều kiện lập hóa đơn tối đa 6.000.000** theo dữ kiện; **sau khi IV-81 đã được chấp nhận và ghi nhận công nợ**, nghĩa vụ chưa trả là **6.000.000**. Không gọi 4.000.000 đồng của hàng **chưa nhận** là khoản phải trả đã ghi sổ.

**Điều cần đối chiếu công bằng:** cùng thời điểm, cùng dữ liệu, cùng quy tắc nghiệp vụ “hóa đơn theo hàng đã nhận”, cùng định nghĩa số lượng mở. Một hệ thống có thể phân biệt trạng thái PO open, received, invoiced, financially posted bằng cách khác; so **ý nghĩa kinh tế**, không ép tên trạng thái và màn hình phải giống nhau.

### 3.3. Các sự kiện sau điểm dừng chỉ dùng để thử mở rộng

Ngày **05/06**, hồ sơ **HOLD-08** đình chỉ **mua mới** do yêu cầu đổi tài khoản: nhánh mua mới 10 chiếc ở **M01** bị chặn, nhưng **40 chiếc còn mở của PO-08** và **công nợ 6.000.000** không tự biến mất. Trưởng mua được phép tiếp tục đơn cũ; **GR-82** nhận **40 chiếc** ngày **07/06**, hóa đơn **IV-82 = 4.000.000**. Khóa thanh toán là lớp kiểm soát riêng, đến **16/06** mới được kiểm soát viên xác minh qua đầu mối đã đăng ký; yêu cầu đổi tài khoản bị bác, tiếp tục tài khoản cũ.

Những sự kiện này giúp lập **bài thử mở rộng** về khóa đối tác và chứng từ, nhưng **không đưa GR-82 vào ảnh chụp GR-81**. Tương tự, chi phí mua của **IN-08 ngày 15/06**, nghiệp vụ bán hàng và các nhánh thuế/vốn lưu động nằm ngoài điểm so chính; nếu thử thì phải ghi một kịch bản khác và tính lại mốc dữ liệu.

## 4. Cố định giả thuyết kiểm thử trước khi mở sandbox

Mỗi hàng trong lab nên có **một yêu cầu**, **một trạng thái kỳ vọng**, **cách quan sát** và **kết luận có giới hạn**:

| Mã kiểm tra | Giả thuyết/điều kiện kiểm chứng | Bằng chứng cần lấy |
|---|---|---|
| **CMP-01** | Có thể quản lý PR-08 đã duyệt cho đúng 100 chiếc HH-08 thuộc phạm vi TM01/M01. | Chứng từ hoặc tương đương, vai trò tạo/duyệt, trạng thái và ngày. |
| **CMP-02** | PO-08 ghi nhận đúng 100 chiếc × 100.000 = 10.000.000 đồng. | Dòng PO, nhà cung cấp, tổ chức mua, kho, chính sách hóa đơn. |
| **CMP-03** | GR-81 chỉ nhận **60 chiếc**, gắn với PO-08, lô L8 và kho K01; nếu tính năng lô/kiện/vị trí không khả dụng, phải ghi rõ giới hạn hoặc cấu hình thiếu. | Chứng từ GR, dòng tham chiếu, số lượng, lô/kiện/vị trí và thời điểm ghi nhận. |
| **CMP-04** | Sau GR-81, phần PO còn nhận **40 chiếc**, giá trị **4.000.000 đồng**. | Số lượng mở và báo cáo/tra cứu PO tại thời điểm dừng. |
| **CMP-05** | Theo chính sách chỉ lập hóa đơn trên hàng đã nhận, tại điểm này số đủ điều kiện **60 chiếc = 6.000.000 đồng**. | Cấu hình matching/invoicing policy và bằng chứng chọn quantity invoice. |
| **CMP-06** | IV-81 trị giá 6.000.000 được chấp nhận và **chưa thanh toán**; quan hệ PO–GR–invoice truy được. | Chứng từ hóa đơn, trạng thái AP và audit/trace document. |
| **CMP-07** | Khi thử hóa đơn nháp **61 chiếc**, dung sai số lượng **0**, phần vượt **1 chiếc = 100.000 đồng** phải được phát hiện/chặn theo quy tắc thử. | Chứng cứ quy tắc cấu hình, trạng thái draft/hold, thông báo lỗi. |
| **CMP-08** | Cùng một hóa đơn không được sinh công nợ trùng nếu nhập lại với cùng nhà cung cấp, số hóa đơn và giá trị. | Lần thử trùng, số bản ghi AP trước/sau, log từ chối hoặc hàng đợi. |
| **CMP-09 (mở rộng)** | HOLD-08 chặn PO mới 10 chiếc ở M01, không tự hủy PO-08 còn 40 và IV-81 còn 6.000.000. | Cấu hình phạm vi khóa, thử PO mới, đối chứng PO/AP cũ. |

Các mã **CMP-01 đến CMP-09** là **mã kiểm tra của bài học**; không phải mã chức năng có sẵn của nhà cung cấp. **CMP-01 đến CMP-06** cấu thành đường cơ bản; các hàng còn lại là kiểm soát/ngoại lệ bổ sung. Không suy luận “không hỗ trợ” chỉ vì chưa có quyền tạo chứng từ hoặc tính năng bị ẩn trong tenant thử.

## 5. Hai tuyến bằng chứng: chạy thử và đọc tài liệu

~~~mermaid
flowchart TD
    A["Chọn sản phẩm, edition, release, phạm vi"] --> B["Khóa dữ kiện TM-08 và kỳ vọng CMP"]
    B --> C{"Có sandbox được cấp quyền, cấu hình phù hợp?"}
    C -->|Có| D["Lập chứng từ, chạy CMP theo thứ tự"]
    D --> E["Lưu ID, màn hình/ảnh/log, thời điểm và cấu hình"]
    C -->|Không| F["Tìm tài liệu chính thức đúng edition/release"]
    F --> G["Ghi trang, revision, điều kiện và đoạn mô tả được hỗ trợ"]
    E --> H["Gán trạng thái bằng chứng và đối chiếu"]
    G --> H
    H --> I{"Có đủ căn cứ kết luận đúng yêu cầu?"}
    I -->|Có| J["Kết luận có phạm vi, nêu giới hạn"]
    I -->|Chưa| K["Ghi CHƯA KIỂM CHỨNG, người kiểm tra tiếp và điều kiện cần"]
    J --> L["Chuyển finding sang fit-gap/SIT/UAT"]
    K --> L
~~~

### 5.1. Tuyến A: sandbox

Sandbox là môi trường thử được cấp quyền, có dữ liệu mẫu và cấu hình xác định. **Đã vào được màn hình** chưa đồng nghĩa **đã chạy đủ quy trình**. Để xác nhận một bước, người thực hiện phải lưu:

- Tên sản phẩm/edition, release/build hoặc phiên bản chính xác; tenant/instance thử, quốc gia nếu liên quan.
- Ngày giờ thử, múi giờ, vai trò người dùng, ngữ cảnh pháp nhân/kho/tổ chức mua; sử dụng ID không tiết lộ bí mật.
- Cấu hình quyết định hành vi: chính sách hóa đơn trên lượng nhận, cách xử lý partial receipt, dung sai, role/approval, bật tính năng hoặc extension nếu có.
- Mã chứng từ thử, dữ liệu đầu vào, thao tác, kết quả thực tế, link/ảnh chụp/trích log theo quy chế bảo mật.
- Điều kiện thử có giữ đúng **trạng thái trước GR-82** hay đã nạp cả đợt hai.
- Người kiểm tra lại bằng chứng và những phần không quan sát được (ví dụ ghi sổ thực tế, điều kiện license, cấu hình production).

Nếu môi trường có dữ liệu dùng chung, đặt mã định danh có quy tắc để tránh đụng chứng từ đang được người khác kiểm tra; **vẫn giữ liên kết nội dung với mã gốc PO-08/GR-81**. Không dùng lệnh thanh toán hoặc tài khoản thật. Các thao tác xóa/hoàn tác thử chỉ thực hiện theo quy trình của môi trường được cấp quyền.

### 5.2. Tuyến B: tài liệu sản phẩm đúng edition

Khi **không có sandbox**, có thể chứng minh rằng tài liệu **mô tả một khả năng/điều kiện** của sản phẩm cụ thể, nhưng không thể khẳng định tenant của dự án đã có hoặc người dùng đã thực thi thành công. Mỗi trích dẫn tài liệu phải ghi:

| Thuộc tính | Ghi nhận bắt buộc |
|---|---|
| Nhà cung cấp và **sản phẩm** | SAP S/4HANA với edition xác định, hoặc Dynamics 365 Finance/SCM hay Business Central với phạm vi cụ thể. |
| **Edition/deployment** | Đúng bản cloud/on-premises tương ứng; không suy từ bản khác. |
| **Phiên bản/release** | Release được tài liệu áp dụng; đối chiếu với bản dự kiến triển khai. |
| **Tên chức năng và điều kiện** | Tài liệu nói hành vi gì, cần cấu hình/module/quyền/add-on nào, có hạn chế nào. |
| **Nguồn có thể truy cập** | URL trang chính thức, mục/tiêu đề cụ thể, ngày xem, revision hoặc ngày cập nhật nếu có. |
| **Mức liên quan với TM-08** | Tài liệu có nêu partial receipt, goods receipt reference, invoice quantity policy hoặc invoice duplicate check không? |
| **Khoảng trống** | Điều gì tài liệu không chứng minh: logic riêng, dữ liệu cụ thể, hiệu năng, audit, tính pháp lý tại dự án. |

Ưu tiên tài liệu sản phẩm chính thức được nhà cung cấp duy trì cho đúng phiên bản, tài liệu cấu hình và release note áp dụng. Một blog, bài quảng bá hoặc trang mô tả khác edition chỉ hỗ trợ **định hướng câu hỏi**, chưa phải bằng chứng tương đương tài liệu kỹ thuật đúng phạm vi. Khi trang không chỉ rõ edition, ghi **“chưa xác nhận phạm vi edition”** và không nâng kết luận.

### 5.3. Thang trạng thái bằng chứng

| Mã trạng thái | Ý nghĩa chính xác | Được phép kết luận |
|---|---|---|
| **OBSERVED / ĐÃ CHẠY** | Có thao tác trên môi trường ghi rõ edition/release và bằng chứng kết quả đúng test case. | “Đã quan sát trong sandbox X, cấu hình Y, ngày Z”; không tự khái quát sang production. |
| **DOCUMENTED / CÓ TÀI LIỆU** | Tài liệu chính thức đúng edition/release mô tả khả năng hoặc quy trình. | “Tài liệu mô tả … với các điều kiện …”; chưa kết luận đã chạy thành công. |
| **PARTIAL / MỘT PHẦN** | Một số bước có bằng chứng, còn thiếu phần quan trọng hoặc chưa cùng cấu hình/phiên bản. | Liệt kê phần đạt và phần còn trống. |
| **UNVERIFIED / CHƯA KIỂM CHỨNG** | Chưa có sandbox phù hợp, chưa tìm được tài liệu đúng phạm vi hoặc bằng chứng chưa đủ. | “Chưa đủ căn cứ kết luận”; ghi hành động tiếp theo. |
| **NOT_APPLICABLE / KHÔNG ÁP DỤNG** | Yêu cầu nằm ngoài phạm vi của cấu hình/đợt triển khai đã được phê duyệt. | Phải có người có thẩm quyền xác nhận lý do loại khỏi phép so. |
| **FAILED / KHÔNG ĐẠT TRONG PHÉP THỬ** | Đã chạy test trên cấu hình xác định và kết quả khác tiêu chí đã chốt. | Ghi sai lệch và giả thuyết nguyên nhân; chưa mặc nhiên kết luận sản phẩm không có khả năng đó. |

**Phân biệt quan trọng:** trạng thái “chưa kiểm chứng” không tương đương “không hỗ trợ”; “có tài liệu” không tương đương “đã chạy”; “đã chạy trên sandbox” không tự chứng minh điều kiện production. Nếu hai nhóm có cùng số liệu nhưng khác mức bằng chứng thì phải **giữ cả số liệu và mức bằng chứng**, không gộp một cột “Có/Không”.

## 6. Chuẩn bị môi trường và dữ liệu kiểm thử

### 6.1. Phiếu môi trường trước khi thử

| Nhóm | Trường cần ghi |
|---|---|
| Nhận diện | Trial ID; nhà cung cấp; sản phẩm; edition; deployment; release/build; ngày giờ, múi giờ. |
| Quyền | Vai trò người tạo PR, duyệt PR/PO, người nhận hàng, kế toán AP; hạn chế không được phép thao tác. |
| Cấu trúc tổ chức | TM01; tổ chức mua M01; kho K01; ánh xạ sang cơ cấu tổ chức đặc thù trong hệ thống. |
| Danh mục | HH-08 tính theo chiếc, NCC-08, điều khoản thanh toán, mã tiền tệ VND; lot L8, HU-81 và vị trí A01 nếu chức năng kho tương ứng được kích hoạt. |
| Chính sách | Phải chứng minh chính sách lập hóa đơn theo lượng đã nhận; ghi cấu hình dung sai và các ngoại lệ. |
| Số dư ban đầu | Tồn, phải trả/phải thu của **ca chính** bằng 0; không cộng dữ liệu của ca thử khác. |
| Cách cô lập | Company/warehouse riêng trong sandbox, bộ mã thử, cách reset hoặc sao lưu trạng thái trước GR-81. |

Một sandbox chỉ có giao diện demo mà không cho tạo PO/GR hoặc không có phân hệ tài chính **chưa đủ** để chạy CMP-01…CMP-06 từ đầu đến cuối. Có thể chạy phần được phép và đánh dấu phần thiếu. Nếu hệ thống hiển thị vị trí/kiện theo một cơ chế kho khác, cần mô tả ánh xạ và cách xác nhận **60 chiếc lô L8** thay vì tự tuyên bố tương đương hoàn toàn.

### 6.2. Quy tắc cố định kịch bản

**Không đổi đầu vào để làm đẹp kết quả:** PO-08 vẫn 100 chiếc, giá 100.000 đồng, GR-81 vẫn 60 chiếc; không nhận thêm 40 trước khi chụp checkpoint. Nếu phần mềm không dùng định danh “GR” hay “PO” như ví dụ, ghi **mã gốc và mã chứng từ hệ thống** trong bảng mapping.

**Không thêm thuế, chiết khấu, cước mua hoặc chênh tỷ giá** vào checkpoint GR-81. Trong TM-08, cước mua 1.000.000 đồng được ghi nhận ngày **15/06** sau điểm so; đưa vào sớm sẽ làm biến dạng giá trị 6.000.000 đồng ở mốc 04/06.

**Không suy trạng thái theo tên màn hình:** với hệ thống có cơ chế nhập hàng, lập hóa đơn và ghi sổ nhiều bước, người học phải ghi **sự kiện thực sự đã hoàn tất** và loại sổ/đối tượng đang xem.

## 7. Kịch bản thao tác chuẩn CMP-01 đến CMP-06

Đây là **script nghiệp vụ**, không phải hướng dẫn bấm nút của một edition cụ thể.

### Bước 0 – Tạo và xác nhận dữ liệu nền

Tạo/chọn TM01, M01, K01, NCC-08, HH-08 và đơn vị chiếc theo khả năng và phân quyền. Xác nhận tồn đầu bằng 0 trong phạm vi thử. Nếu dùng số mã khác do hệ thống hạn chế định dạng, ghi mapping ví dụ “PO-08 ↔ Document number được hệ thống sinh”; không thay đổi ý nghĩa.

**Bằng chứng:** phiếu cấu hình, bộ master data và người có quyền sửa/duyệt, đặc biệt mã nhà cung cấp và tài khoản thử.

### Bước 1 – Yêu cầu mua PR-08

Ngày **01/06/2026**, tạo yêu cầu mua **100 chiếc HH-08** và xác nhận đã được duyệt trong phạm vi quyền hợp lệ. Nếu sandbox không có quyền/phân hệ thể hiện PR, có thể bắt đầu từ PO khi được cho phép nhưng **CMP-01 = PARTIAL hoặc UNVERIFIED**, không tự điền “đã kiểm chứng PR”.

**Bằng chứng:** ngày, số lượng, mã tổ chức, người duyệt và trạng thái theo thuật ngữ gốc.

### Bước 2 – Đặt PO-08

Ngày **02/06/2026**, tạo PO-08 cho **NCC-08**, **100 chiếc × 100.000 VND**; kiểm thành tiền **10.000.000 VND**. Gắn với yêu cầu PR-08 nếu hệ thống hỗ trợ và có quyền. Ghi rõ chính sách hóa đơn theo lượng đã nhận ở cấu hình phù hợp.

**Bằng chứng:** ảnh hoặc trích dữ liệu PO line, trạng thái phê duyệt, ngày hẹn giao, tiền tệ và cấu hình liên quan.

### Bước 3 – Nhập đợt đầu GR-81

Ngày **04/06/2026**, tiếp nhận **60 chiếc HH-08**, lô **L8**, kiện **HU-81**, vị trí **A01**, kho **K01**; chứng từ mang mã gốc **GR-81**. Hàng đạt chất lượng. Xác nhận đã ghi **đúng 60**, không tự “nhận đủ” 100.

**Điểm dừng bắt buộc:** chụp/ghi giá trị **received = 60**, **remaining to receive = 40**, **received value = 6.000.000**, **remaining value = 4.000.000**, trước khi chạy bất cứ bước GR-82 nào.

Nếu hệ thống chỉ có thể thể hiện lượng còn nhận qua báo cáo, lưu truy vấn/báo cáo và công thức; không đánh đồng một trường “open quantity” khác định nghĩa. Nếu không có quyền truy cập lot/HU/bin, ghi cụ thể phần **không kiểm chứng**.

### Bước 4 – Kiểm quyền lập hóa đơn theo số đã nhận

Trước khi nhập IV-81, xác nhận bộ dữ liệu ở trạng thái **PO 100 / GR 60 / đã đối chiếu hóa đơn 0**. Theo quy tắc TM-08, hóa đơn được chấp nhận tối đa **60 chiếc × 100.000 = 6.000.000** ở thời điểm này.

Có thể cần cấu hình chính sách invoice matching/quantity trong sản phẩm hoặc phân hệ phù hợp; không mặc định sản phẩm tự chặn khi **chưa bật chính sách**. Ghi cách cấu hình và lưu bằng chứng kết quả khi thử.

### Bước 5 – Nhập IV-81 và xem AP

Ngày **04/06/2026**, nhập hóa đơn **IV-81 = 6.000.000 VND** tham chiếu PO-08/GR-81 theo khả năng hệ thống. Xác nhận **chưa thanh toán**. Theo ca TM-08 sau khi hóa đơn được chấp nhận và ghi nhận công nợ, khoản AP còn mở là **6.000.000 VND**.

Ở sản phẩm thực tế, sự kiện **lưu nháp**, **xác thực/đối chiếu**, **ghi sổ**, **đủ điều kiện trả** và **trả tiền** có thể là nhiều trạng thái. Phải ghi rõ đã thử tới bước nào. Nếu không có phân hệ AP trong sandbox thì CMP-06 chưa được chứng minh, dù đã lập chứng từ mua hàng.

### Bước 6 – Truy vết giao dịch và kết thúc checkpoint

Kiểm tra từ PO-08 có thể truy đến lần nhận GR-81, hóa đơn IV-81 và số phải trả; đối chiếu trên báo cáo hoặc hồ sơ giao dịch. Chốt bằng chứng, ghi trạng thái CMP-01…CMP-06 và **không** tự tiếp tục đến GR-82, thanh toán hoặc cước mua nếu chưa chuyển thành test case khác.

Mỗi bước phải ghi **kỳ vọng – thực tế – chứng cứ – ngoại lệ – trạng thái kiểm chứng**. Khi test thất bại, giữ nguyên dữ liệu lỗi/log trong phạm vi cho phép, không sửa dữ liệu gốc rồi chỉ chụp kết quả thành công.

## 8. Nhánh kiểm soát độc lập cho hóa đơn vượt nhận

Phụ lục TM-08 có bài thử riêng: trên chính điểm GR-81, giá mua **100.000 đồng/chiếc**, dung sai số lượng **0** và **chưa có hóa đơn hợp lệ khác đã ghép trước test**. Người dùng thử lưu nháp hóa đơn **61 chiếc**:

| Chỉ số | Giá trị |
|---|---:|
| Đã nhận GR-81 | **60 chiếc** |
| Hóa đơn nháp đề nghị | **61 chiếc** |
| Vượt lượng nhận | **1 chiếc** |
| Đơn giá | **100.000 đồng/chiếc** |
| Giá trị vượt lượng nhận | **100.000 đồng** |
| Kỳ vọng theo chính sách bài | **Giữ/chặn** hóa đơn nháp vượt lượng nhận; chỉ ghi bản hợp lệ 60 chiếc. |

**Không sửa GR-81 thành 61 chiếc** để làm thông báo biến mất. Hãy quan sát hệ thống có cho lưu nháp, có kiểm khi ghi sổ, có chặn trả tiền hoặc cần cấu hình riêng; ghi đúng điểm kiểm soát thực tế. Mức đáp ứng chỉ được xác nhận đầy đủ khi đường xử lý ngoại lệ thực thi đúng tiêu chí của bài.

Sau khi xử lý, thử nhập lại cùng **nhà cung cấp, số hóa đơn và giá trị** phải kích hoạt kiểm soát trùng theo chính sách; nếu chưa chạy, đánh dấu **UNVERIFIED**. Đây là **nhánh độc lập**: cần reset hoặc quay về checkpoint sạch; **không được cộng hóa đơn 61 và hóa đơn 60** thành 121 chiếc hay cộng đôi AP.

## 9. Nhánh khóa nhà cung cấp sau checkpoint

Ngày **05/06/2026**, xuất hiện **HOLD-08** vì đề nghị đổi tài khoản nhận tiền. Yêu cầu thực hành tách **ba lớp**:

| Lớp kiểm soát | Kết quả kỳ vọng theo TM-08 |
|---|---|
| **Chặn đặt mua mới** | Người mua không tạo được PO mới **10 chiếc HH-08** với NCC-08 tại **M01** trong lúc HOLD-08 còn hiệu lực. |
| **Giữ cam kết trước đó** | PO-08 **còn 40 chiếc chưa nhận**, công nợ **6.000.000** của IV-81 vẫn phải theo dõi. |
| **Thanh toán độc lập** | Khóa thanh toán vẫn có hiệu lực cho đến khi người có quyền kiểm soát hoàn tất xác minh ngày **16/06**; yêu cầu đổi tài khoản bị bác, dùng lại tài khoản cũ đã xác minh. |

Trưởng mua cho tiếp nhận **40 chiếc còn mở** của **PO-08** vào ngày **07/06**, tạo **GR-82** và **IV-82 = 4.000.000**, nhưng **không tự mở quyền mua mới**. Không cho người đề nghị thay tài khoản tự gỡ khóa. Nếu nền tảng chỉ hỗ trợ một loại block trong cấu hình đang thử, cần ghi **loại block, mức áp dụng, tác động ngoài ý muốn và phương án workflow/extension cần xem xét**; không tự khẳng định ba lớp được tách như ý.

Một nhánh khác trong TM-08 chỉ chặn **IV-81**: nếu không có block cấp đối tác, **IV-82 có thể vẫn được đề xuất thanh toán**. Vì vậy kết luận “đã chặn hóa đơn A thì mọi hóa đơn nhà cung cấp đều bị chặn” là sai nếu chưa xét **phạm vi của khóa**.

Đây là bài thử mở rộng về phân quyền và điều kiện kiểm soát; **không thay đổi kết quả checkpoint ngày 04/06**. Khi lập báo cáo, ghi rõ **TEST CASE CMP-09** dùng snapshot riêng để tránh trộn với CMP-01…CMP-06.

## 10. Dùng tài liệu SAP đúng sản phẩm, edition và phiên bản

Nếu chọn tuyến **SAP**, trước khi tìm tài liệu phải điền: sản phẩm chính xác (ví dụ một lựa chọn thuộc họ **SAP S/4HANA**), edition/deployment, release, phạm vi mua hàng – kho – hóa đơn – AP, loại role và ngôn ngữ/quốc gia của môi trường dự kiến.

**Lộ trình tìm tài liệu** (là chỉ dẫn phương pháp, không phải kết quả tra cứu của bài):

1. Vào trung tâm trợ giúp/tài liệu chính thức của SAP được doanh nghiệp cho phép sử dụng.
2. Chọn **đúng sản phẩm, edition và release** đã ghi ở phiếu môi trường.
3. Tìm các khái niệm nghiệp vụ tương ứng: purchase requisition, purchase order, goods receipt, partial goods receipt, invoice verification/invoice matching, invoice based on goods receipt, vendor/supplier payment block.
4. Xem điều kiện áp dụng: loại PO, quy tắc khớp, định nghĩa trạng thái chứng từ, cấu hình kho và yêu cầu phân quyền.
5. Chép vào phiếu bằng chứng **tiêu đề mục, URL, thời điểm xem, release và câu mô tả ngắn bằng lời của người học**; không trích nguyên một tài liệu dài.
6. Đối chiếu tài liệu với test case TM-08. Nếu tài liệu chỉ mô tả “goods receipt” nhưng không nói **partial receipt = 60, open = 40**, chưa đánh dấu CMP-04 là đã chứng minh toàn bộ.

**Không được suy ra** hệ thống SAP bất kỳ mặc nhiên sử dụng đúng tên mã GR-81, HU-81 hoặc cùng màn hình, cùng định khoản, cùng ngưỡng invoice matching. Nếu tài liệu chứng minh quy tắc nhưng sandbox chưa chạy, gán **DOCUMENTED** và ghi việc cần thử; nếu tài liệu chỉ có cho edition khác, gán **UNVERIFIED** cho edition đang xét.

Ví dụ cách mô tả kết quả tài liệu **đúng ngữ nghĩa**:

> “Tài liệu của [sản phẩm/edition/release ghi tại phiếu] mô tả [khả năng với điều kiện X]. Chưa thực hiện thao tác PO-08/GR-81 trong sandbox; chưa xác minh ảnh hưởng của chính sách đối chiếu hóa đơn tại TM01. Trạng thái: DOCUMENTED cho khả năng mô tả, UNVERIFIED cho kết quả 60/40 trên dữ liệu ca.”

Đoạn trên là **mẫu câu**, không khẳng định tài liệu nào đã được đọc hoặc tính năng nào hiện có.

## 11. Dùng tài liệu Dynamics đúng phạm vi ứng dụng

Nếu chọn tuyến **Microsoft Dynamics**, phải chọn trước **Dynamics 365 Finance và Supply Chain Management** hoặc **Dynamics 365 Business Central**; không được dùng lẫn tài liệu của hai sản phẩm để chứng minh cùng một test.

**Lộ trình tìm tài liệu**:

1. Chọn sản phẩm đúng với phương án đang xét trong tài liệu Microsoft Learn/nguồn chính thức.
2. Ghi release/phiên bản ứng dụng và phạm vi tài liệu; nếu trang cập nhật nhưng không ghi release rõ, đánh dấu rủi ro phạm vi.
3. Đọc riêng phần **purchase order**, **product receipt/receiving**, **vendor invoice**, **matching/tolerances**, **accounts payable** và các điều kiện liên quan; tên gọi chức năng có thể khác giữa sản phẩm.
4. Tìm rõ quy tắc xử lý **partial receipt** và số lượng hóa đơn có thể đối chiếu, vai trò/phê duyệt, trạng thái ghi sổ và các điều kiện bật cấu hình.
5. Ghi vị trí chứng cứ và điều kiện, rồi so với **CMP-01…CMP-06** của TM-08.

Ví dụ một tài liệu mô tả quy trình **vendor invoice matching** chưa chứng minh rằng môi trường cụ thể đang bật chính sách kiểm tra số lượng hoặc người dùng có role để xem trạng thái. Nếu không có sandbox, có thể đánh giá **tính phù hợp ở mức tài liệu**, nhưng cần đưa phần cấu hình và kết quả thực thi vào danh sách **cần xác minh** trước quyết định triển khai.

Đối với các video, khóa học hoặc ảnh màn hình trên bản demo cũ, không suy luận chúng còn áp dụng cho phiên bản hiện tại. Nếu khác tên trường, đọc **ý nghĩa chứng từ và trạng thái**, không ép giao diện Dynamics phải trùng SAP.

## 12. Ma trận đối chứng SAP/Dynamics sử dụng được ngay

Ma trận dưới đây là **biểu mẫu cần điền khi lab**, không phải kết quả điều tra thật. Mặc định chưa thực hiện sandbox và chưa gắn tài liệu nào nên **không có ô nào được đánh dấu OBSERVED hay DOCUMENTED**.

| ID | Kỳ vọng TM-08 | SAP-A: kết quả và chứng cứ | DYN-A: kết quả và chứng cứ |
|---|---|---|---|
| CMP-01 | PR-08 đã duyệt, 100 chiếc | **UNVERIFIED** – điền edition, role, PR ID, nguồn chứng cứ. | **UNVERIFIED** – điền đúng sản phẩm, role, PR ID, nguồn chứng cứ. |
| CMP-02 | PO-08 = 10.000.000 đồng | **UNVERIFIED** – chưa có bản ghi PO. | **UNVERIFIED** – chưa có bản ghi PO. |
| CMP-03 | GR-81 = 60 chiếc lô L8 tại K01 | **UNVERIFIED** – cần ghi nhận receipt, kho/lô/kiện. | **UNVERIFIED** – cần ghi nhận receipt, kho/lô/kiện. |
| CMP-04 | Còn nhận 40 chiếc = 4.000.000 đồng | **UNVERIFIED** – cần report sau GR-81. | **UNVERIFIED** – cần report sau GR-81. |
| CMP-05 | Đủ điều kiện hóa đơn = 60 chiếc/6.000.000 đồng | **UNVERIFIED** – cần xác nhận chính sách và đối chiếu. | **UNVERIFIED** – cần xác nhận chính sách và đối chiếu. |
| CMP-06 | IV-81 = 6.000.000; chưa trả | **UNVERIFIED** – cần AP evidence. | **UNVERIFIED** – cần AP evidence. |
| CMP-07 | Nháp 61 chiếc vượt 1 chiếc/100.000 | **UNVERIFIED** – thử khi đã cấu hình dung sai 0. | **UNVERIFIED** – thử khi đã cấu hình dung sai 0. |
| CMP-08 | Chặn hóa đơn trùng theo bộ khóa đã quy định | **UNVERIFIED** – cần thử hai lần ghi nhận. | **UNVERIFIED** – cần thử hai lần ghi nhận. |
| CMP-09 | Block mua mới, giữ đơn cũ/công nợ, payment block độc lập | **UNVERIFIED** – thử snapshot ngày 05/06. | **UNVERIFIED** – thử snapshot ngày 05/06. |

Nếu chỉ được chạy một nền tảng, giữ cột còn lại **UNVERIFIED (chưa thử)**. Nếu có tài liệu SAP nhưng sandbox Dynamics, hai loại bằng chứng vẫn được lưu riêng; chỉ đối chiếu những **khẳng định tương đương về phạm vi và độ tin cậy**, không xếp hạng tính năng chỉ bằng số ô có màu.

### 12.1. Sổ bằng chứng có thể kiểm toán

| Trường | Cách ghi |
|---|---|
| **Evidence ID** | Ví dụ **EV-SAP-A-CMP04-01**, gắn với test ID. |
| **Nền tảng và giới hạn** | Tên sản phẩm, edition, release/build, tenant, module, locale/role. |
| **Nguồn** | **Sandbox** (URL/bản ghi/ảnh được phép) hoặc **Document** (URL mục tài liệu/revision, ngày xem). |
| **Dữ kiện** | PO-08 100 chiếc, GR-81 60 chiếc; trường khác biệt có giải thích và mapping. |
| **Kỳ vọng** | Open to receive 40 chiếc; giá trị 4.000.000 đồng. |
| **Thực tế** | Số nhìn thấy hoặc quy tắc trong tài liệu; **để trống nếu chưa có bằng chứng**. |
| **Trạng thái** | OBSERVED / DOCUMENTED / PARTIAL / UNVERIFIED / FAILED / NOT_APPLICABLE. |
| **Cấu hình** | Ví dụ chính sách invoice matching; nêu **chưa xác định** nếu không biết. |
| **Người thực hiện/soát xét** | Người thử, giờ thử theo múi giờ và người xác minh kết luận. |
| **Vấn đề tiếp theo** | Ticket fit-gap, cần quyền, cần cấu hình hoặc cần test bổ sung; owner/hạn. |

Mẫu một ghi nhận khi **chưa có bất kỳ bằng chứng thực thi nào**:

> **EV-DYN-A-CMP05-01** — DYN-A: sản phẩm/edition/release **chưa được khai báo**. Đầu vào TM-08 yêu cầu invoice eligibility 60 chiếc = 6.000.000 đồng sau GR-81. Chưa chạy sandbox và chưa có trang tài liệu đúng phiên bản. **Kết quả thực tế: chưa xác định. Trạng thái: UNVERIFIED.** Hành động: xác định edition, xác nhận cấu hình invoicing policy và chạy PO-08/GR-81 trên tenant được cấp phép.

Mẫu minh bạch này tốt hơn việc điền “Có” mà không chỉ ra kết quả nào đã được quan sát.

## 13. Đối chiếu theo ý nghĩa thay vì ép giao diện giống nhau

Hai hệ thống có thể khác cấu trúc chứng từ, nhưng vẫn đáp ứng cùng kết quả kiểm soát. Hãy lập bảng ánh xạ **mục tiêu nghiệp vụ** sang **chứng từ của edition đã xác minh**, thay vì suy đoán chức năng chỉ từ một tên menu.

| Mục đích nghiệp vụ | Câu hỏi đối chiếu | Sai lầm phải tránh |
|---|---|---|
| PR được duyệt | Có chốt người yêu cầu, người phê duyệt, lượng mua và ngân sách không? | Chụp PR nháp rồi ghi “đã duyệt”. |
| PO có giá trị cam kết | Có 100 chiếc ở giá 100.000, đúng NCC-08/TM01 không? | Dùng đơn vị khác hoặc tính cả thuế dù ca chính quy định bằng 0. |
| Nhận một phần | Sau GR-81 số nhận ròng có đúng 60 và còn 40 không? | Thấy trạng thái “Open” rồi cho là 40 mà không có số lượng. |
| Khả năng lập hóa đơn | Có xác nhận được cấu hình chỉ cho lượng nhận hoặc xử lý sai lệch tương đương không? | Kết luận từ chính sách mặc định chưa kiểm tra. |
| Công nợ phải trả | IV-81 đã ghi sổ và chưa thanh toán? | Nhầm “draft” hoặc “posted” với “paid”. |
| Kiểm soát nhà cung cấp | Mua mới, đơn cũ và payment block có đúng các lớp khác nhau không? | Dùng một checkbox block rồi khẳng định mọi lớp đã được thử. |

Khi phần mềm có cấu hình **chấp nhận hóa đơn trước khi nhận**, bản thân khả năng đó không có nghĩa nhà cung cấp “không đáp ứng” TM-08. Cần xác định **có thể cấu hình** chính sách bài yêu cầu hay không, mức chặn tại thời điểm nào, và giao dịch có thể được giải phóng sai hay không. Chỉ kết luận không đạt trong phép thử khi đã áp dụng điều kiện tương ứng và ghi được sai lệch.

### 13.1. Tách khác biệt giải pháp, cấu hình và thiếu chứng cứ

Mỗi phát hiện cần được phân loại:

- **Product fit:** khả năng chuẩn trong sản phẩm/edition đã được xác nhận.
- **Configuration fit:** cần cấu hình phù hợp nhưng không đổi mục tiêu nghiệp vụ.
- **Extension/integration:** cần phát triển, bên thứ ba hoặc tích hợp ngoài.
- **Process change:** cần đổi cách vận hành của doanh nghiệp; chủ quy trình phải phê duyệt.
- **Evidence gap:** chưa có quyền, chưa rõ edition, chưa test hoặc tài liệu không đủ; **chưa được xếp là product gap**.

Cách phân loại này ngăn quyết định mua sai do lỗi thiết lập tenant, thiếu quyền hoặc dùng tài liệu của edition không tương thích.

## 14. Cách xử lý trường hợp chỉ đọc tài liệu, không có sandbox

Trong điều kiện học tập, bạn có thể không có tài khoản SAP/Dynamics. Khi đó vẫn có thể hoàn thành phần **đánh giá tài liệu** của bài:

1. Xác định sản phẩm/edition/release cụ thể trong đề xuất giả định.
2. Mở nguồn tài liệu chính thức đúng phạm vi; lưu title, section, URL, ngày xem và điều kiện áp dụng.
3. Tách từng lời mô tả từ tài liệu thành giả thuyết test case CMP tương ứng.
4. Chấm **DOCUMENTED** chỉ cho mệnh đề tài liệu thực sự chứng minh. Những chỉ tiêu 60/40/6.000.000 chưa được chạy vẫn phải được đánh dấu **UNVERIFIED** ở cột kết quả thực thi.
5. Lập **danh sách thử nghiệm cần thực hiện** trước fit-gap sign-off hoặc lựa chọn cuối cùng: ai cấp sandbox, vai trò nào, dữ liệu nào, điều kiện và hạn.

Ví dụ hồ sơ “đã tìm thấy mô tả nhận một phần” có thể giúp lên kịch bản **CMP-03**, nhưng nếu tài liệu không đề cập quy tắc hóa đơn theo lần nhận thì **CMP-05 còn thiếu chứng cứ**. Cũng không nên chép một ảnh màn hình SAP vào hàng Dynamics với lý do “ERP nào cũng tương tự”.

Nếu tài liệu có phiên bản khác, ghi rõ: **“Tham khảo ngoài phạm vi: [edition/release]. Không dùng làm bằng chứng cho [edition/release đang xét].”**. Cách ghi này vẫn có ích để đặt câu hỏi nhà cung cấp, đồng thời bảo vệ tính trung thực của kết luận.

## 15. Các lỗi thường gặp khi làm lab so nền tảng

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| So hai sản phẩm ở hai phạm vi khác nhau | Kết quả tưởng là ưu/nhược điểm tính năng nhưng thực ra do edition/module. | Chốt sản phẩm, edition, release, quyền, localization và module trước. |
| Lấy demo nhà cung cấp tự chọn | Không có dữ kiện chung để so số lượng/công nợ. | Dùng cùng **PO-08, GR-81, IV-81** và một script kỳ vọng. |
| Lấy toàn PO 100 để lập hóa đơn sau GR 60 | Bỏ qua chính sách “theo hàng đã nhận”, làm sai giá trị. | CMP-05 kiểm 60 chiếc, **6.000.000 đồng**. |
| Cộng tiếp GR-82 vào kết quả chụp GR-81 | Mất thời điểm đối chứng và làm lệch số mở. | Reset/chụp snapshot ngay trước lần nhận 40 tiếp theo. |
| Gọi “đã chứng minh” khi mới đọc tài liệu | Không biết tenant, cấu hình hay quyền thực tế. | Dùng **DOCUMENTED** và lập yêu cầu chạy lại. |
| Gọi “không hỗ trợ” khi không thấy nút | Có thể thiếu role, license hoặc chính sách bật tính năng. | Ghi **UNVERIFIED** hoặc PARTIAL, yêu cầu xác minh nguyên nhân. |
| Chỉ lưu ảnh, không ghi phiên bản/giờ | Người khác không thể tái hiện và kiểm tra. | Điền evidence ID, edition, release, cấu hình, thời điểm và owner. |
| So tên chức năng thay vì kiểm soát | Hai hệ thống có thuật ngữ khác nhau. | So số liệu và trạng thái nghiệp vụ, lập mapping chứng từ. |
| Trộn nhánh hóa đơn 61 vào bản chính 60 | Sai AP và số lượng phải đối chiếu. | Dùng snapshot riêng, reset sau từng test. |
| Dùng tài khoản ngân hàng thật trong dữ liệu thử | Lộ thông tin nhạy cảm, nguy cơ thao tác nhầm. | Chỉ dùng dữ liệu giả lập và quyền sandbox. |
| Chỉ báo số “pass” không nêu giới hạn | Hội đồng hiểu nhầm mức sẵn sàng production. | Báo cáo trạng thái bằng chứng và điều kiện chưa thử. |

## 16. Bài thực hành: lập báo cáo đối chứng có thể tái hiện

### Đề bài

Bạn tham gia nhóm lựa chọn giải pháp cho **TM01**. Nhóm đã thống nhất dùng ca **TM-08**, chỉ xét mốc **04/06/2026** và yêu cầu so với **một** phương án SAP hoặc Dynamics. Hãy chuẩn bị hồ sơ để người khác có thể chạy lại, với các dữ liệu:

- **PR-08** ngày **01/06**, **100 chiếc HH-08**; **PO-08** ngày **02/06** cho **NCC-08**, giá **100.000 VND/chiếc**.
- **GR-81** ngày **04/06**, nhận **60 chiếc**, lô **L8**, kiện **HU-81**, vị trí **A01**, kho **K01**.
- **IV-81** chấp nhận **6.000.000 đồng**, chưa thanh toán.
- Chính sách **lập hóa đơn theo hàng đã nhận**; chưa nhập GR-82; thuế, chiết khấu và chênh tỷ giá ở ca chính bằng **0**.

Nhiệm vụ:

1. Chọn **một sản phẩm và edition** cụ thể trong nhóm SAP hoặc Dynamics; tạo “phiếu phạm vi” gồm release, module, cấu hình, role và kiểu bằng chứng có sẵn. Nếu chưa có thông tin, để **CHƯA XÁC ĐỊNH**.
2. Điền kỳ vọng CMP-01…CMP-06, tính số lượng còn nhận và giá trị đủ điều kiện lập hóa đơn tại GR-81.
3. Nếu có sandbox, chạy thử và nộp ít nhất **ba bằng chứng có ID** gồm PO, GR và điều kiện invoice; nếu không có sandbox, nộp **ba mục cần tra tài liệu** kèm trường edition/release/URL cần thu thập. Chỉ ghi **DOCUMENTED** khi đã thực sự tìm được trang phù hợp.
4. Viết báo cáo **hai cột**: “Khả năng được tài liệu mô tả” và “Kết quả đã quan sát”. Không tự điền “Có” ở cột thứ hai từ dữ liệu tài liệu.
5. Lập một nhánh riêng kiểm **hóa đơn nháp 61 chiếc** với dung sai số lượng **0**, giải thích vì sao vượt và cách khóa.
6. Liệt kê ít nhất **bốn phần chưa được kiểm chứng**, với owner, cách kiểm và mức ưu tiên xử lý trước quyết định.

### 16.1. Mẫu nộp bài

| ID | Đầu vào/kỳ vọng | Thực tế trên SAP/Dynamics | Nguồn/mức bằng chứng | Còn thiếu gì? |
|---|---|---|---|---|
| CMP-02 | PO-08, 100 chiếc, 10.000.000 | *Điền sau khi thử/đọc tài liệu* | *OBSERVED / DOCUMENTED / UNVERIFIED* | Edition, cấu hình hoặc bằng chứng cần bổ sung |
| CMP-03 | GR-81, 60 chiếc, lô L8 tại K01 | *Điền* | *Điền* | Lot/HU/bin, quyền hoặc ghi sổ chưa kiểm |
| CMP-04 | Còn nhận 40 chiếc | *Điền* | *Điền* | Trường số lượng mở có định nghĩa tương đương? |
| CMP-05 | Hóa đơn theo lượng nhận: 6.000.000 | *Điền* | *Điền* | Chính sách matching và thời điểm chặn |
| CMP-06 | IV-81 6.000.000 chưa trả | *Điền* | *Điền* | Trạng thái AP/ghi sổ và đường truy vết |

### 16.2. Đáp án tự đối chiếu về **dữ liệu nghiệp vụ**

**Số lượng còn nhận: 100 − 60 = 40 chiếc.** Giá trị PO ban đầu **100 × 100.000 = 10.000.000 đồng**; giá trị đã nhận/đủ điều kiện hóa đơn tại GR-81 **60 × 100.000 = 6.000.000 đồng**; giá trị chưa nhận **40 × 100.000 = 4.000.000 đồng**. Sau khi IV-81 đã được chấp nhận và ghi nhận công nợ, số AP chưa trả theo ca là **6.000.000 đồng**.

Nhánh ngoại lệ riêng: hóa đơn **61 chiếc** vượt **1 chiếc**, trị giá **100.000 đồng** so với lượng nhận **60 chiếc** ở dung sai **0**; bản nháp sai lệch cần bị giữ/chặn theo thiết kế của bài. Khi sửa về **60 chiếc**, mới kiểm điều kiện ghi nhận hợp lệ; gửi lại cùng hóa đơn không được làm phát sinh khoản phải trả trùng.

**Không có “đáp án SAP/Dynamics sẵn có” trong dữ liệu thực hành.** Câu trả lời về hệ thống chỉ hợp lệ khi người học cung cấp edition/release, bằng chứng sandbox hoặc tài liệu thực sự kiểm tra, mô tả được điều kiện tương ứng và phân biệt rõ giới hạn. Việc điền số kỳ vọng đúng **không chứng minh sản phẩm đã chạy đúng số đó**.

### 16.3. Rubric đánh giá bài nộp

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt |
|---|---:|---|
| Khóa dữ kiện TM-08 và tính đúng điểm GR-81 | **25** | Đúng 100/60/40, 10/6/4 triệu, IV-81 chưa trả, không cộng GR-82. |
| Xác định đúng phạm vi sản phẩm | **20** | Ghi rõ SAP/Dynamics thuộc sản phẩm, edition/release/module nào; ghi thiếu thông tin trung thực. |
| Chất lượng test script và đối chứng | **20** | CMP có bước, kỳ vọng, kết quả theo thời điểm và nhánh 61 chiếc độc lập. |
| Tính đầy đủ của nguồn/bằng chứng | **20** | ID, URL/ảnh/log hợp lệ, ngày thử/xem, cấu hình, role và kết quả có thể truy vết. |
| Nhận diện phần chưa kiểm và hành động tiếp | **15** | Không lẫn DOCUMENTED với OBSERVED; có owner, việc phải làm và rủi ro. |
| **Tổng** | **100** | |

Rubric chỉ chấm **chất lượng phương pháp và hồ sơ lab**; không suy ra nền tảng nào phù hợp hơn khi thiếu phép thử ngang bằng.

## 17. Bàn giao kết quả lab cho lựa chọn giải pháp và triển khai

Khi kết thúc, hồ sơ nên có bốn phần:

1. **Bộ giả định và dữ kiện khóa:** TM-08, mốc GR-81, định nghĩa số lượng nhận/mở và chính sách hóa đơn.
2. **Thông tin nền tảng:** sản phẩm, edition, release, cấu hình và phạm vi quyền; liên kết tài liệu hoặc sandbox được phép.
3. **Ma trận CMP và evidence register:** kỳ vọng, thực tế, mức bằng chứng, khác biệt và rủi ro.
4. **Danh mục việc tiếp theo:** fit-gap, yêu cầu cấu hình, demo/PoC bổ sung, người chịu trách nhiệm, ngày cần xác nhận trước khi quyết định.

Các finding có thể trở thành:

| Finding | Bước xử lý tiếp |
|---|---|
| Chưa chứng minh nhận từng phần và open PO | Bổ sung proof-of-concept hoặc SIT trên sandbox đúng edition. |
| Tài liệu mô tả invoice matching nhưng chưa biết cấu hình | Tạo quyết định thiết kế/fit-gap, xác nhận rule và test negative case 61 chiếc. |
| Thiếu quyền truy cập AP | Yêu cầu môi trường/role phù hợp hoặc nêu giới hạn khi đánh giá đề xuất. |
| Phạm vi supplier/payment block không rõ | Tổ chức workshop với mua sắm, AP và kiểm soát; chạy riêng CMP-09. |
| Khác tên chứng từ giữa nền tảng | Lập bảng mapping nguồn–đích và chuẩn hóa báo cáo theo ý nghĩa nghiệp vụ. |

**Không được dùng ma trận lab để tự ký nghiệm thu sản phẩm**. Bằng chứng lab hỗ trợ lựa chọn và quyết định thiết kế; khi triển khai thực tế vẫn cần SIT/UAT theo cấu hình đã chốt, đối soát dữ liệu, phân quyền, điều kiện go-live và chuyển giao vận hành.

## 18. Checklist hoàn thành bài đối chứng

- [ ] Ghi đúng **TM-08 / TM01 / K01 / HH-08 / NCC-08 / PO-08 / GR-81 / IV-81** và các ngày chứng từ.
- [ ] Dừng trước GR-82; kết quả chính **100 đặt, 60 nhận, 40 còn mở, 6.000.000 đủ điều kiện lập hóa đơn**.
- [ ] Không đưa thuế, cước mua ngày 15/06 hoặc các nhánh độc lập vào giá trị tại GR-81.
- [ ] Ghi rõ sản phẩm SAP hoặc Dynamics **đúng edition, release/build, module, country/role và cấu hình**.
- [ ] Nếu dùng sandbox: đã lưu ID giao dịch, ngày giờ, thao tác và kết quả thực tế có thể kiểm tra lại.
- [ ] Nếu dùng tài liệu: đã lưu URL/mục, đúng phiên bản, ngày xem và điều kiện áp dụng.
- [ ] Chỉ đánh dấu **OBSERVED** khi thật sự đã chạy; chỉ đánh dấu **DOCUMENTED** khi có trang tài liệu đúng phạm vi.
- [ ] Giữ **UNVERIFIED** cho các kết quả chưa chứng minh, không suy ra “không hỗ trợ”.
- [ ] Có test sai lệch **61 so với 60**, dư **1 chiếc/100.000 đồng** và kiểm soát nhập trùng ở nhánh riêng.
- [ ] Nếu thử khóa đối tác: phân biệt chặn mua mới, đơn mua cũ và khóa thanh toán.
- [ ] Ma trận nêu **kết quả kỳ vọng, kết quả thực tế, evidence ID, trạng thái, giới hạn, owner và việc cần làm**.
- [ ] Kết luận chỉ trong phạm vi đã thử; những gì cần nghiệm thu/SIT/UAT hoặc cấu hình bổ sung được giao tiếp tục.

**Kết luận:** một phép so ERP đáng tin cậy không bắt đầu từ bảng “tính năng có/không”, mà từ **cùng nghiệp vụ, cùng dữ kiện, cùng mốc và bằng chứng cùng cấp độ**. Với TM-08, mốc **GR-81 = 60 nhận / 40 còn mở / 6.000.000 đồng đủ điều kiện lập hóa đơn** là chuẩn kiểm tra; phần SAP hoặc Dynamics chỉ được kết luận khi đã xác định **đúng sản phẩm, edition và phiên bản**, có kết quả sandbox hoặc tài liệu phù hợp, đồng thời công khai những gì **chưa được kiểm chứng**.
