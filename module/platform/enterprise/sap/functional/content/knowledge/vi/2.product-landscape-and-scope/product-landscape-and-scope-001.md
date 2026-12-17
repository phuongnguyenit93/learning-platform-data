# Xác định SAP ECC hoặc SAP S/4HANA trước khi thiết kế giải pháp

## Mục tiêu học tập

Trước khi chọn chức năng, giao dịch, cách cấu hình hay phương án mở rộng, người làm SAP Functional phải biết chính xác hệ thống nào sẽ thực hiện nghiệp vụ. Câu trả lời “công ty đang dùng SAP”, “đã lên HANA” hoặc “người dùng làm trên Fiori” chưa đủ để quyết định thiết kế.

Xác định sai nền tảng có thể dẫn tới đề xuất chức năng chưa được cung cấp, chuẩn bị dữ liệu chủ sai mô hình, dùng cách cấu hình không phù hợp hoặc đối chiếu bút toán bằng nguồn dữ liệu không đúng. Những sai sót này ảnh hưởng trực tiếp tới tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics.

Sau bài học, bạn có thể:

- Phân biệt SAP ECC, SAP S/4HANA, SAP HANA và SAP Fiori.
- Thu thập bằng chứng về sản phẩm, phiên bản, hình thức triển khai và môi trường nguồn/đích.
- Nhận diện các khác biệt quan trọng đối với dữ liệu chủ, chứng từ, kế toán và thiết kế chức năng.
- Chuyển thông tin nền tảng thành quyết định thiết kế và kế hoạch kiểm chứng có thể truy lại.

Các release và mã thành phần trong ví dụ chỉ dùng để nhận diện, không phải đề xuất phiên bản mới nhất. Nội dung về chức năng cụ thể phải được xác minh với tài liệu và hệ thống đích tương ứng.

## 1. Phân biệt sản phẩm, cơ sở dữ liệu và giao diện

### 1.1. SAP ECC và SAP S/4HANA là các thế hệ sản phẩm ERP

**SAP ECC**, viết đầy đủ là SAP ERP Central Component, là thành phần ERP cốt lõi thuộc thế hệ SAP ERP. Trong hồ sơ hệ thống, bạn có thể gặp các tên như SAP ERP 6.0 và các enhancement package, thường viết tắt EHP.

**SAP S/4HANA** là thế hệ ERP kế tiếp, được xây dựng trên SAP HANA, với các thay đổi về mô hình dữ liệu và năng lực ứng dụng. Không nên mô tả S/4HANA đơn giản là “ECC chạy nhanh hơn trên cơ sở dữ liệu mới”. [SAP Learning — Describing the Technical Layers and Deployment Variants of SAP S/4HANA](https://learning.sap.com/courses/exploring-sap-cloud-erp/describing-the-technical-layers-and-deployment-variants-of-sap-s-4hana_b81ddd87-646f-4c28-89e0-e29815cb59d5).

### 1.2. SAP HANA là nền tảng cơ sở dữ liệu, không tự xác định sản phẩm ERP

Một hệ thống SAP ERP/ECC có thể chạy trên SAP HANA trong cấu hình sản phẩm được hỗ trợ. Do đó, nhìn thấy tên database là HANA không chứng minh hệ thống đã chuyển thành SAP S/4HANA.

Danh mục sản phẩm của SAP liệt kê riêng SAP ERP với các EHP, bao gồm phiên bản cho HANA, và SAP S/4HANA với thành phần dẫn đầu khác nhau. Đây là ví dụ cho việc phải đọc tên sản phẩm thay vì suy từ database. [SAP Support — SAP Product Versions](https://support.sap.com/en/my-support/software-downloads/support-package-stacks/product-versions.html).

### 1.3. SAP Fiori là trải nghiệm và hệ sinh thái ứng dụng, không phải bằng chứng duy nhất về backend

Fiori không chỉ xuất hiện cùng S/4HANA. SAP cũng cung cấp ứng dụng Fiori cho SAP Business Suite/SAP ERP. Ngược lại, trong các hình thức triển khai S/4HANA phù hợp, người dùng vẫn có thể sử dụng SAP GUI hoặc các công nghệ giao diện khác cho những chức năng được hỗ trợ.

Tài liệu SAP Fiori cho Business Suite nêu các ứng dụng kết nối tới SAP ERP, bao gồm các phạm vi MM, SD và tài chính. Vì vậy, một màn hình có ô ứng dụng hoặc một URL Fiori chưa đủ để xác định sản phẩm xử lý nghiệp vụ. [SAP Help — SAP Fiori Cloud for SAP Business Suite](https://help.sap.com/docs/r/p/SAP_FIORI_CLOUD).

| Thông tin quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Database là SAP HANA | Hệ thống đang dùng HANA ở lớp cơ sở dữ liệu được quan sát | Backend ERP chắc chắn là S/4HANA |
| Người dùng mở Fiori launchpad | Có một điểm truy cập ứng dụng theo kiến trúc Fiori | Mọi ứng dụng kết nối cùng một backend hoặc đều thuộc S/4HANA |
| Người dùng dùng SAP GUI | Có kênh truy cập SAP GUI trong môi trường đó | Backend chắc chắn là ECC |
| Hệ thống được đặt trên hạ tầng cloud | Hạ tầng hoặc dịch vụ có yếu tố cloud | Sản phẩm là S/4HANA Cloud Public Edition |
| Tên kết nối có chữ S4 hoặc HANA | Một người đã đặt nhãn như vậy | Sản phẩm và release đã được xác minh |
| Installed Product Versions cho backend nghiệp vụ | Có bằng chứng trực tiếp về sản phẩm và phiên bản đã cài | Mọi chức năng của sản phẩm đều đã sẵn sàng dùng |

## 2. Cần xác định nhiều hơn hai nhãn ECC hoặc S/4HANA

Việc phân loại ECC hay S/4HANA là bước đầu. Một thiết kế có thể đúng với S/4HANA ở release này nhưng không phù hợp với release khác, hoặc khác cách triển khai giữa Public Edition và Private Edition.

### Hồ sơ nền tảng tối thiểu

| Nhóm thông tin | Nội dung cần thu thập | Vì sao functional cần biết |
|---|---|---|
| Sản phẩm ERP | Tên sản phẩm đầy đủ | Chọn mô hình chức năng và dữ liệu phù hợp |
| Phiên bản | Release, EHP nếu có, FPS/SPS/SP hoặc thông tin cập nhật liên quan | Xác minh tính sẵn có và thay đổi của chức năng |
| Hình thức triển khai | Với S/4HANA: on-premise, Cloud Private Edition hoặc Cloud Public Edition theo thông tin đã xác nhận | Xác định cơ chế cấu hình, mở rộng và quản lý vòng đời |
| Backend nghiệp vụ | Hệ thống thực sự tạo đơn, nhận hàng, hóa đơn và bút toán | Tránh đọc nhầm phiên bản của front-end hoặc hệ thống trung gian |
| Môi trường | Nguồn hiện tại, đích dự kiến, phát triển, kiểm thử, vận hành | Thiết kế cho đúng đối tượng và đánh giá được độ đại diện của môi trường thử |
| Phạm vi chức năng | Thành phần, add-on, giải pháp ngành và chức năng được dùng | Có sản phẩm chưa đồng nghĩa có mọi năng lực cần thiết |
| Tổ chức và bản địa hóa | Quốc gia, company code, plant và các đơn vị liên quan | Đánh giá đúng phạm vi nghiệp vụ và yêu cầu địa phương |
| Hệ thống liên quan | Kho, lập kế hoạch, bán hàng, ngân hàng, tích hợp hoặc báo cáo ngoài ERP | Xác định điểm bàn giao và nguồn dữ liệu |
| Bằng chứng | Nguồn, thời điểm và người xác nhận | Có thể kiểm tra lại khi nền tảng thay đổi |

“Phiên bản SAP” có thể bị dùng để chỉ SAP GUI, SAP_BASIS, database hoặc ERP. Khi trao đổi cần hỏi rõ lớp nào. Phiên bản SAP GUI trên máy người dùng không thay thế phiên bản sản phẩm ERP ở backend.

## 3. Cách xác minh theo trình tự

### Bước 1 — Xác định nơi nghiệp vụ thực sự được xử lý

Bắt đầu từ một nghiệp vụ thuộc phạm vi thiết kế: ví dụ đơn mua và nhận hàng tại một plant, hoặc hóa đơn bán và phải thu tại một company code. Xác định backend tạo và lưu các chứng từ đó.

Trong một landscape có nhiều hệ thống, Fiori có thể là điểm vào chung. Một dịch vụ trung gian, cổng người dùng hoặc hệ thống báo cáo cũng có thể hiển thị dữ liệu từ ERP khác. Cần phối hợp với nhóm Basis, quản trị ứng dụng hoặc kiến trúc để xác nhận đường đi; không chỉ đọc tên máy chủ đang mở trong trình duyệt.

### Bước 2 — Đọc thông tin sản phẩm và thành phần của backend

Trong các hệ thống ABAP có SAP GUI và quyền thích hợp, có thể kiểm tra qua **System → Status**, mở phần chi tiết và **Installed Product Versions**. Ghi lại tên sản phẩm và phiên bản, rồi đối chiếu phần thành phần phần mềm khi cần.

SAP mô tả việc kiểm tra Installed Product Versions trong bài hướng dẫn lập kế hoạch triển khai hệ thống. Đường dẫn giao diện có thể thay đổi theo ngữ cảnh truy cập, nhưng mục tiêu là đọc thông tin sản phẩm đã cài trên đúng backend. [SAP Learning — Understanding Implementation Planning](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/understanding-implementation-planning-1).

Với môi trường không cung cấp đường truy cập đó, đặc biệt dịch vụ cloud, dùng thông tin phiên bản được cung cấp qua cơ chế quản trị hoặc trợ giúp của môi trường và xác nhận với người quản trị. Không yêu cầu mở một giao dịch GUI chỉ vì tài liệu của một edition khác sử dụng giao dịch ấy.

### Bước 3 — Dùng thành phần phần mềm để đối chiếu, không suy diễn từ một tên bất kỳ

Ví dụ nhận diện từ danh mục sản phẩm SAP:

- SAP ERP 6.0 EHP8 gắn với thành phần dẫn đầu **SAP_APPL 618**.
- SAP S/4HANA 2023 gắn với thành phần dẫn đầu **S4CORE 108**.

Đây là ví dụ có chủ đích, không phải bảng ánh xạ đầy đủ cho mọi release. Cần đối chiếu đúng phiên bản trong nguồn SAP và danh sách sản phẩm đã cài. Thành phần giao diện hoặc nền tảng dùng chung không thay thế việc xác nhận sản phẩm ERP.

Nếu hồ sơ có tên sản phẩm lịch sử như SAP S/4HANA Finance trên SAP ERP, hoặc nhiều thành phần khiến kết luận chưa rõ, chuyển thông tin cho nhóm quản trị xác nhận phạm vi sản phẩm. Không kết luận toàn bộ logistics đã là S/4HANA chỉ vì có một thành phần tài chính hoặc một bảng dữ liệu đặc trưng.

### Bước 4 — Xác nhận edition và mô hình vận hành

Đối với S/4HANA, phải xác định edition từ hồ sơ hệ thống, dịch vụ và xác nhận của người phụ trách. Một nhãn sản phẩm kỹ thuật có chữ “on premise” không tự chứng minh máy chủ được đặt tại văn phòng khách hàng; Private Edition có thể dùng cùng nền tảng mã phần mềm với bản on-premise.

Phạm vi cấu hình, khả năng mở rộng và mô hình vận hành khác nhau giữa các offering. Tài liệu so sánh của SAP phân biệt Public Edition, Private Edition và SAP S/4HANA on-premise theo những chiều này. [SAP Help — Offering Comparison](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/b89b8b9026e1456bb2a1df7c0d59c937/1485d139460246d2a4b936c0bb0ca272.html).

Không dùng “cloud” như một từ đồng nghĩa với Public Edition, và không dùng “khách hàng quản lý server” để suy ra mọi quyền tùy biến đều được phép trong dự án.

### Bước 5 — Chốt nguồn hiện tại và đích thiết kế

Một doanh nghiệp có thể đang vận hành ECC nhưng xây giải pháp cho S/4HANA đích. Khi đó cần lưu hai hồ sơ:

- **Nguồn:** sản phẩm, phiên bản, dữ liệu, chức năng và tích hợp hiện tại.
- **Đích:** sản phẩm, release, edition, phạm vi và cơ chế kỹ thuật sẽ sử dụng sau triển khai.

Thông tin “đang dùng ECC” giải thích hiện trạng; thông tin đích mới quyết định cách thiết kế tương lai. Ngược lại, kế hoạch chuyển đổi chưa làm một môi trường ECC hiện tại trở thành S/4HANA để bạn có thể kiểm thử ngay mọi tính năng đích trên đó.

### Bước 6 — Lưu kết luận và những phần còn chưa xác minh

Hồ sơ nền tảng nên có ngày xác nhận, nguồn bằng chứng và người chịu trách nhiệm. Nếu release đích chưa chốt, ghi rõ các quyết định thiết kế còn phụ thuộc. Có thể tiếp tục làm rõ mục tiêu nghiệp vụ, luồng chứng từ và dữ liệu cần đối chiếu, nhưng chưa nên cam kết mã ứng dụng, đường cấu hình hay kỹ thuật mở rộng cụ thể.

## 4. Những khác biệt tác động trực tiếp tới thiết kế functional

### 4.1. Khách hàng và nhà cung cấp: xác minh mô hình Business Partner

Trong SAP S/4HANA, Business Partner là mô hình dẫn đầu để quản lý dữ liệu khách hàng và nhà cung cấp. Thiết kế cần xem vai trò và phạm vi dữ liệu phục vụ tài chính, mua hàng hoặc bán hàng; không chỉ tạo được tên và địa chỉ là đủ.

Khi chuyển đổi từ ERP, cần đánh giá Customer/Vendor Integration và mối liên hệ giữa mã BP với dữ liệu customer/supplier. Không mặc định số BP và số khách hàng hoặc nhà cung cấp luôn giống nhau. [SAP Learning — Defining Business Partner Settings](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/defining-business-partner-settings_ac8473d2-c4ef-4c41-850c-206e6fad8476).

Với ECC, cần xác minh mô hình customer/vendor và các công cụ quản lý dữ liệu thực tế đang dùng. Một hệ thống ECC có thể có thêm BP hoặc giải pháp quản trị dữ liệu tích hợp; vì thế câu “có BP là S/4HANA” cũng không phải cách nhận diện sản phẩm đáng tin cậy.

Tác động tới công việc functional gồm:

- Xác định trường dữ liệu và vai trò cần cho từng bước nghiệp vụ.
- Thiết kế số hiệu, trách nhiệm duy trì và kiểm tra trùng dữ liệu.
- Kiểm chứng dữ liệu tài chính và mua/bán trong đúng phạm vi tổ chức.
- Kiểm tra ánh xạ mã đối tác trên giao diện với hệ thống ngoài.
- Chạy quy trình thực tế để chứng minh đối tác sử dụng được từ đơn tới hóa đơn và công nợ.

### 4.2. FI và CO: hiểu Universal Journal nhưng vẫn phải đối chiếu

SAP S/4HANA sử dụng Universal Journal để tích hợp dữ liệu kế toán tài chính và quản trị; ACDOCA là bảng dòng dữ liệu quan trọng của mô hình này. Tuy nhiên, không phải tất cả bảng kế toán đều biến mất: SAP xác nhận BKPF và BSEG vẫn tồn tại với vai trò tương ứng. [SAP Help — Universal Journal: FAQ](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html).

Điều này dẫn tới hai yêu cầu thiết kế:

1. Không sao chép nguyên logic báo cáo hoặc cách đọc dữ liệu từ ECC mà chưa kiểm tra mô hình đích.
2. Không bỏ kiểm chứng nghiệp vụ chỉ vì dữ liệu FI và CO được tích hợp chặt hơn.

Bút toán có thể cân nhưng sai tài khoản, cost center, profit center, kỳ hoặc đối tác. Khi đọc dữ liệu báo cáo cần rõ đang xem góc nhìn nào, ledger nào, tiền tệ nào và ngày nào. Không cộng mọi dòng ở nhiều ledger hoặc nhiều biểu diễn tiền tệ để so với một giá trị hóa đơn.

Người tư vấn functional nên xác định ngữ nghĩa và quy tắc đối chiếu. Nhóm kỹ thuật sau đó chọn nguồn dữ liệu hoặc giao diện được hỗ trợ cho đúng hệ thống. Việc biết tên một bảng không có nghĩa truy cập trực tiếp bảng là phương án phù hợp cho mọi edition hoặc mọi tích hợp.

### 4.3. MM, SD, PP và logistics: giữ mục tiêu nghiệp vụ, xác minh cách thực hiện

Các khái niệm đơn mua, nhận hàng, đơn bán, giao hàng, lệnh sản xuất và hóa đơn vẫn là nền tảng để phân tích quy trình. Tuy vậy, giao dịch, chức năng thay thế, cấu trúc dữ liệu, khả năng tích hợp và phạm vi sẵn có có thể khác giữa các sản phẩm và release.

| Phạm vi | Điều cần xác minh trước thiết kế |
|---|---|
| Mua hàng và tồn kho | Cách tạo và xử lý chứng từ, kiểm soát hóa đơn, dữ liệu đối tác, định giá, tài khoản và nguồn báo cáo |
| Bán hàng | Quản lý đơn, điều kiện giá, tín dụng, giao hàng, lập hóa đơn và chuyển kế toán trong phạm vi đích |
| Sản xuất | Cách hoạch định, dữ liệu vật tư/BOM/routing, thực hiện lệnh, ghi nhận tiêu dùng và chi phí |
| Logistics và kho | Nơi thực thi kho, quan hệ với ERP, kiểu chứng từ, trạng thái và cách đồng bộ |
| Kế toán và kiểm soát chi phí | Mô hình dữ liệu, đối tượng quản trị, định giá, báo cáo và các công việc đóng kỳ liên quan |

Không mặc định rằng chuyển sang S/4HANA tự động kích hoạt mọi khả năng lập kế hoạch, kho hoặc phân tích mới. Cũng không kết luận một chức năng nghiệp vụ đã mất chỉ vì một mã giao dịch cũ không còn được dùng; có thể có giải pháp hoặc cách thực hiện kế tiếp.

SAP cung cấp Simplification Item Catalog để tra những thay đổi theo phạm vi chức năng và phiên bản, bao gồm trường hợp chức năng hoặc giao dịch được thay thế. Phải chọn đúng nguồn và đích, đọc điều kiện liên quan rồi kiểm tra trên tình huống thực tế. [SAP Learning — Using the Simplification Item Catalog](https://learning.sap.com/courses/functions-innovations-in-sap-s-4hana-sales/using-the-simplification-item-catalog_a0206f27-5847-4602-a7a6-8f6c82d747ae).

### 4.4. Giao diện và ứng dụng: chốt sản phẩm cùng release

Tên ứng dụng trong tài liệu hoặc một video không bảo đảm ứng dụng đó khả dụng trên hệ thống của bạn. Cần xác định ứng dụng thuộc sản phẩm nào, release nào, các thành phần cần có, điều kiện cấu hình và quyền phù hợp.

SAP Fiori Apps Reference Library cho phép so sánh ứng dụng giữa các phiên bản sản phẩm và xem ứng dụng kế tiếp khi có. Đây là một nguồn hỗ trợ đánh giá thay đổi, không thay cho việc kiểm tra triển khai và vai trò tại hệ thống đích. [SAP Help — Comparing Apps in Different Product Versions](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/b7e71dc537a74ea2b2d6e6c1783dbacb.html).

Nếu người dùng chưa thấy ứng dụng, cần phân biệt bốn khả năng: sản phẩm không hỗ trợ, thiếu điều kiện triển khai, chưa cấu hình hoặc chưa có quyền. Mỗi khả năng dẫn tới việc xử lý khác nhau.

### 4.5. Cấu hình và mở rộng: không dùng một hướng dẫn cho mọi edition

Hướng dẫn cấu hình bằng giao dịch hoặc đường IMG trong một hệ thống ECC hay S/4HANA on-premise không mặc định áp dụng nguyên vẹn cho Public Edition. Tương tự, một kỹ thuật mở rộng cổ điển từng dùng được ở nguồn không có nghĩa được cho phép ở đích.

Đối với mỗi quyết định, cần ghi:

- Cơ chế cấu hình hoặc mở rộng của sản phẩm và edition đích.
- Điểm mở rộng, API hoặc công cụ được hỗ trợ trong release cần dùng.
- Phạm vi tổ chức, dữ liệu và quy trình chịu ảnh hưởng.
- Cách vận chuyển hoặc kích hoạt thay đổi theo landscape thực tế.
- Trách nhiệm kiểm thử, vận hành và xử lý sau nâng cấp.

Không chọn phát triển mới chỉ vì chưa tìm thấy cách cũ; trước tiên cần xác minh cách chuẩn hoặc chức năng thay thế ở đích.

## 5. Ví dụ: cùng một yêu cầu mua hàng, hai nền tảng khác nhau

### 5.1. Yêu cầu nghiệp vụ chung

Doanh nghiệp cần mua tồn kho 50 cái vật tư M, đơn giá 100.000 VND/cái. Nhận đủ hàng trước, sau đó ghi nhận một hóa đơn đầy đủ và đối chiếu công nợ.

Giả định học tập: không có tồn đầu, thuế, phụ phí, chênh lệch giá, ngoại tệ, xuất kho, trả hàng hoặc đảo; các bước thuộc cùng kỳ đã chọn. Đơn vị tính là cái, tiền tệ VND, tổng giá trị 5.000.000 VND. Chưa thực hiện thanh toán.

Kết quả nghiệp vụ mong đợi:

- Sau nhận hàng: tăng 50 cái và 5.000.000 VND giá trị tồn.
- Bút toán khái niệm nhận hàng: Nợ tồn kho 5.000.000, Có GR/IR 5.000.000.
- Sau hóa đơn: Nợ GR/IR 5.000.000, Có phải trả nhà cung cấp 5.000.000.
- Sau chuỗi: tồn 50 cái trị giá 5.000.000, GR/IR của ca cân, khoản phải trả còn 5.000.000 vì chưa thanh toán.

Đây là mô hình đơn giản hóa để kiểm chứng tính nhất quán, không phải mô tả mọi biến thể định giá hoặc hóa đơn.

### 5.2. Những điểm thiết kế phải rẽ nhánh

| Thành phần | Khi đích là ECC | Khi đích là S/4HANA |
|---|---|---|
| Dữ liệu nhà cung cấp | Xác minh mô hình vendor, phạm vi mua hàng và kế toán cùng công cụ quản lý đang dùng | Xác minh BP, dữ liệu customer/supplier liên quan, vai trò và phạm vi tổ chức cần thiết |
| Chức năng xử lý | Chọn chức năng được ECC/release/add-on của hệ thống hỗ trợ | Chọn chức năng được release và edition S/4HANA đích hỗ trợ |
| Giao diện người dùng | Không giả định chỉ có SAP GUI; kiểm tra ứng dụng thực tế | Không giả định mọi bước bắt buộc cùng một ứng dụng Fiori |
| Cấu hình và mở rộng | Dựa vào nền tảng, chức năng và ràng buộc của ECC cụ thể | Dựa vào release, edition và cơ chế mở rộng của S/4HANA cụ thể |
| Bằng chứng kế toán | Xác định báo cáo/chứng từ và ngữ nghĩa dữ liệu của hệ thống nguồn | Xác định góc nhìn journal, công nợ, ledger và tiền tệ phù hợp; không sao chép cách tổng hợp nguồn |
| Tích hợp | Xác minh giao diện, định danh và quy tắc đang dùng | Đánh giá lại giao diện, ánh xạ BP/supplier và tương thích với đích |
| Kiểm thử | Dữ kiện và kết quả nghiệp vụ đã chốt | Giữ mục tiêu nghiệp vụ, bổ sung phép kiểm cho những thay đổi nền tảng và luồng dữ liệu |

Số tiền kỳ vọng không thay đổi chỉ vì đổi sản phẩm. Điều thay đổi là điều kiện dữ liệu, cách thực hiện, nguồn bằng chứng và những điểm cần xác minh thêm.

### 5.3. Ví dụ lỗi do nhận diện sai nền tảng

Nhóm chức năng được báo “đã lên HANA”, nên viết thiết kế tạo nhà cung cấp theo S/4HANA và lấy Universal Journal làm nguồn mặc định cho đối chiếu. Sau đó xác minh sản phẩm cho thấy backend vẫn là SAP ERP 6.0 trên HANA.

Cách xử lý đúng là cập nhật hồ sơ nền tảng, kiểm tra lại các giả định và điều chỉnh thiết kế theo hệ thống đích đã xác nhận. Không nên yêu cầu nhóm kỹ thuật tạo dữ liệu hoặc nguồn báo cáo theo mô hình đã giả định chỉ để giữ nguyên tài liệu.

Nếu dự án thực sự sẽ chuyển sang S/4HANA trước khi giải pháp được đưa vào sử dụng, cần chốt lại đích và môi trường chứng minh. Có thể cần hai phần kiểm chứng: hiện trạng ECC để hiểu dữ liệu và giải pháp S/4HANA để xác nhận hành vi sau chuyển đổi.

## 6. Nối thông tin nền tảng với quyết định thiết kế

Chỉ lưu ảnh màn hình phiên bản là chưa đủ. Cần giải thích thông tin đó ảnh hưởng gì tới từng quyết định.

| Mã quyết định minh họa | Thông tin nền tảng liên quan | Nội dung phải chốt | Bằng chứng cần có |
|---|---|---|---|
| D-01 — Dữ liệu nhà cung cấp | Sản phẩm và mô hình dữ liệu đích | Vai trò, phạm vi tổ chức, ánh xạ số hiệu và trách nhiệm duy trì | Dữ liệu mẫu dùng được trong đơn, hóa đơn và công nợ |
| D-02 — Ứng dụng nhận hàng | Release, edition và thành phần giao diện | Chức năng được dùng, điều kiện triển khai, vai trò người dùng | Thực hiện được với tài khoản đại diện và kết quả lượng/giá trị đúng |
| D-03 — Báo cáo đối chiếu | Mô hình kế toán và nguồn dữ liệu đích | Chứng từ, góc nhìn, ledger, tiền tệ, bộ lọc | Đối chiếu được về tập chứng từ gốc của ca |
| D-04 — Mở rộng kiểm tra | Cơ chế mở rộng và giao diện được phép | Điểm chạy, dữ liệu vào/ra và hành vi lỗi | Trình diễn trên môi trường phù hợp cùng phép kiểm ngoại lệ |
| D-05 — Chuyển đổi hoặc nâng cấp | Phiên bản nguồn và đích | Dữ liệu, chức năng và tích hợp nào chịu thay đổi | Phân tích chênh lệch, kiểm thử và đối chiếu sau thay đổi |

Nếu không thể điền cột thông tin nền tảng, quyết định nên được đánh dấu còn phụ thuộc, kèm người và bước xác minh. Không để mã giao dịch hay tên API trở thành cam kết khi nền tảng đích chưa được xác nhận.

## 7. Những điều cần kiểm chứng trước khi chốt thiết kế

### Bằng chứng nền tảng

- Đã xác định đúng backend xử lý nghiệp vụ và đúng môi trường.
- Có tên sản phẩm, release và mức cập nhật cần thiết.
- Đã xác nhận edition và mô hình triển khai khi liên quan.
- Nguồn hiện tại và đích thiết kế được ghi riêng nếu khác nhau.
- Thành phần, add-on và hệ thống ngoài liên quan đã được nhận diện.

### Bằng chứng chức năng

- Tài liệu đang tham chiếu áp dụng cho đúng sản phẩm, release và edition.
- Chức năng hoặc ứng dụng đã được xác minh về phạm vi đáp ứng.
- Dữ liệu chủ và tổ chức cần dùng đã được làm rõ.
- Cách cấu hình và mở rộng phù hợp với ràng buộc của đích.
- Các tác động tới lượng, giá trị, chứng từ, bút toán và đối tượng chi phí có tiêu chí đối chiếu.

### Bằng chứng thực thi

- Môi trường thử đại diện đủ cho điểm cần chứng minh; nếu chưa, giới hạn được nêu rõ.
- Người kiểm thử có vai trò và dữ liệu phù hợp.
- Đã kiểm tra ít nhất luồng chính và những ngoại lệ quan trọng của yêu cầu.
- Có thể truy từ kết quả tới chứng từ nguồn và phiên bản thiết kế.
- Những vấn đề chưa xác minh có chủ sở hữu và không bị ghi thành đã hoàn thành.

## 8. Mẫu hồ sơ nhận diện nền tảng

```text
Mục đích thiết kế:
Quy trình và tổ chức áp dụng:

Nguồn hiện tại:
- Sản phẩm ERP:
- Release/EHP/mức cập nhật:
- Backend và môi trường:
- Cơ sở dữ liệu:
- Edition/hình thức triển khai đã xác nhận:

Đích thiết kế, nếu khác nguồn:
- Sản phẩm ERP:
- Release/mức cập nhật:
- Edition/hình thức triển khai:
- Môi trường dùng để chứng minh:

Thành phần/add-on/phạm vi chức năng liên quan:
Hệ thống ngoài và điểm bàn giao:
Kênh truy cập và vai trò người dùng:
Nguồn bằng chứng, ngày và người xác nhận:
Các khác biệt ảnh hưởng thiết kế:
Các quyết định còn phụ thuộc và bước xác minh:
```

Hồ sơ này không thay thế kiểm kê kỹ thuật đầy đủ. Nó cung cấp phần thông tin nền tảng mà functional cần để tránh áp dụng sai mô hình và để phối hợp rõ ràng với nhóm Basis, kỹ thuật, dữ liệu và người dùng nghiệp vụ.

## 9. Bài tập tự đối chiếu

### Đề bài

Bạn nhận ba mô tả độc lập:

1. “Database là HANA, người dùng có Fiori. Installed Product Versions tại backend nghiệp vụ ghi SAP ERP 6.0 với EHP8.”
2. “Người dùng chủ yếu dùng SAP GUI. Installed Product Versions tại backend ghi SAP S/4HANA 2023. Hồ sơ dịch vụ xác nhận Cloud Private Edition.”
3. “Công ty đang chạy ECC nhưng dự định đưa giải pháp mới vào sử dụng sau dự án chuyển sang S/4HANA. Release và edition đích chưa được chốt.”

Với mỗi mô tả, hãy trả lời:

- Có thể phân loại nền tảng đến mức nào?
- Điều gì chưa được phép suy ra?
- Công việc functional nào có thể tiếp tục và công việc nào phải đợi bằng chứng bổ sung?

### Tự đối chiếu

**Trường hợp 1:** Đây là hệ thống SAP ERP/ECC theo bằng chứng sản phẩm đã nêu. HANA và Fiori không làm nó trở thành S/4HANA. Có thể tiếp tục phân tích theo nền tảng ECC đã xác nhận, nhưng vẫn phải kiểm tra mức cập nhật, chức năng, add-on và phạm vi thực tế trước khi chọn giải pháp cụ thể.

**Trường hợp 2:** Đây là SAP S/4HANA 2023 với Cloud Private Edition theo các bằng chứng đã cho. SAP GUI không chứng minh ECC. Có thể đánh giá thiết kế theo release và edition này, nhưng không được suy ra mọi ứng dụng đã triển khai, mọi dữ liệu đã có hoặc mọi phương án tùy biến đều được dự án cho phép.

**Trường hợp 3:** Hiện trạng là ECC, đích mới chỉ được xác định ở mức họ sản phẩm S/4HANA. Có thể tiếp tục làm rõ mục tiêu nghiệp vụ, phạm vi, dữ liệu nguồn, luồng chứng từ và kết quả kế toán mong đợi. Những quyết định phụ thuộc release/edition như ứng dụng, cơ chế cấu hình, API và điểm mở rộng cần được ghi là chưa chốt và xác minh sau khi đích được xác nhận.

Một thiết kế SAP Functional đáng tin cậy phải chỉ rõ mình áp dụng cho hệ thống nào và dựa vào bằng chứng gì. Nhận diện đúng ECC hoặc S/4HANA, rồi xác nhận release, edition và phạm vi thực tế, giúp chuyển kinh nghiệm nghiệp vụ thành giải pháp có thể thực thi và kiểm chứng từ dữ liệu chủ tới chứng từ và bút toán.